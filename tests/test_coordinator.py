"""Tests for the Kuvasz DataUpdateCoordinator."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.kuvasz_uptime.api import (
    KuvaszApiError,
    KuvaszAuthError,
    KuvaszClient,
)
from custom_components.kuvasz_uptime.coordinator import (
    _MAX_PARALLEL_STATS_REQUESTS,
    KuvaszCoordinator,
)
from tests.conftest import (
    DNS_MONITOR_STATS,
    DNS_MONITOR_UP,
    DOCKER_MONITOR_STATS,
    DOCKER_MONITOR_UP,
    HTTP_MONITOR_STATS,
    HTTP_MONITOR_UP,
    ICMP_MONITOR_STATS,
    ICMP_MONITOR_UP,
    PUSH_MONITOR_STATS,
    PUSH_MONITOR_UP,
    SETTINGS_RESPONSE,
    SETTINGS_RESPONSE_NO_DNS,
    SETTINGS_RESPONSE_NO_DOCKER,
    SETTINGS_RESPONSE_NO_ICMP,
    SETTINGS_RESPONSE_NO_TCP,
    TCP_MONITOR_STATS,
    TCP_MONITOR_UP,
    make_config_entry,
)

DEFAULT_STATS = {
    "http": HTTP_MONITOR_STATS,
    "push": PUSH_MONITOR_STATS,
    "icmp": ICMP_MONITOR_STATS,
    "tcp": TCP_MONITOR_STATS,
    "dns": DNS_MONITOR_STATS,
    "docker": DOCKER_MONITOR_STATS,
}


def _make_client(
    monitors=None, stats=None, monitors_error=None, settings=None, stats_error=None
):
    stats = stats or {}
    client = MagicMock(spec=KuvaszClient)
    client.get_settings = AsyncMock(return_value=settings or SETTINGS_RESPONSE)
    if monitors_error:
        client.get_all_monitors = AsyncMock(side_effect=monitors_error)
    else:
        client.get_all_monitors = AsyncMock(return_value=list(monitors or []))

    async def _stats(spec, monitor_id, period):
        if stats_error:
            raise stats_error
        return stats.get(spec.key, DEFAULT_STATS[spec.key])

    client.get_monitor_stats = AsyncMock(side_effect=_stats)
    return client


def _requested_type_keys(client):
    """Return the keys of the monitor types the coordinator asked to fetch."""
    (monitor_types,), _ = client.get_all_monitors.call_args
    return {m.key for m in monitor_types}


class TestCoordinatorFetch:
    async def test_returns_all_monitors(self, hass):
        monitors = [HTTP_MONITOR_UP, PUSH_MONITOR_UP, ICMP_MONITOR_UP]
        client = _make_client(monitors=monitors)
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert len(coordinator.data.monitors) == 3

    async def test_stats_keyed_by_type_and_id(self, hass):
        monitors = [HTTP_MONITOR_UP, PUSH_MONITOR_UP, ICMP_MONITOR_UP]
        client = _make_client(monitors=monitors)
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert "http_1" in coordinator.data.stats
        assert "push_20" in coordinator.data.stats
        assert "icmp_30" in coordinator.data.stats

    async def test_monitor_stats_helper(self, hass):
        client = _make_client(
            monitors=[HTTP_MONITOR_UP], stats={"http": HTTP_MONITOR_STATS}
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        stats = coordinator.data.monitor_stats("http", 1)
        assert stats["uptimeHistory"]["uptimeRatio"] == 0.9987

    async def test_raises_update_failed_on_api_error(self, hass):
        client = _make_client(monitors_error=KuvaszApiError("network down"))
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.last_update_success is False
        assert isinstance(coordinator.last_exception, UpdateFailed)
        assert coordinator.last_exception.translation_key == "update_failed"
        assert coordinator.last_exception.translation_placeholders == {
            "error": "network down"
        }

    async def test_raises_auth_failed_on_auth_error(self, hass):
        client = _make_client()
        client.get_settings = AsyncMock(side_effect=KuvaszAuthError("bad key"))
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.last_update_success is False
        assert isinstance(coordinator.last_exception, ConfigEntryAuthFailed)
        assert coordinator.last_exception.translation_key == "auth_failed"

    async def test_stats_fetch_failure_does_not_crash_coordinator(self, hass):
        """A stats fetch error for one monitor should not abort the whole update."""
        client = _make_client(
            monitors=[HTTP_MONITOR_UP],
            stats_error=KuvaszApiError("stats unavailable"),
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.last_update_success is True
        assert coordinator.data.monitor_stats("http", 1) == {}

    async def test_stats_auth_error_triggers_reauth(self, hass):
        """A rejected key on the stats endpoints must not be swallowed."""
        client = _make_client(
            monitors=[HTTP_MONITOR_UP], stats_error=KuvaszAuthError("bad key")
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.last_update_success is False
        assert isinstance(coordinator.last_exception, ConfigEntryAuthFailed)

    async def test_stats_requests_have_bounded_concurrency(self, hass):
        monitors = [{**HTTP_MONITOR_UP, "id": i} for i in range(12)]
        client = _make_client(monitors=monitors)
        in_flight = 0
        peak = 0

        async def _stats(spec, monitor_id, period):
            nonlocal in_flight, peak
            in_flight += 1
            peak = max(peak, in_flight)
            await asyncio.sleep(0)
            in_flight -= 1
            return HTTP_MONITOR_STATS

        client.get_monitor_stats = AsyncMock(side_effect=_stats)
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.last_update_success is True
        assert client.get_monitor_stats.await_count == 12
        assert peak == _MAX_PARALLEL_STATS_REQUESTS
        assert len(coordinator.data.stats) == 12

    async def test_empty_monitor_list(self, hass):
        client = _make_client(monitors=[])
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.data.monitors == []
        assert coordinator.data.stats == {}

    async def test_monitor_stats_returns_empty_dict_for_unknown_key(self, hass):
        client = _make_client(monitors=[HTTP_MONITOR_UP])
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.data.monitor_stats("http", 9999) == {}

    async def test_monitor_lookup_by_type_and_id(self, hass):
        """Monitors of different types may share an ID without colliding."""
        push_with_same_id = {**PUSH_MONITOR_UP, "id": 1}
        client = _make_client(monitors=[HTTP_MONITOR_UP, push_with_same_id])
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.data.monitor("http", 1)["name"] == "My Website"
        assert coordinator.data.monitor("push", 1)["name"] == "My Cron Job"
        assert coordinator.data.monitor("http", 9999) == {}


class TestCoordinatorMonitorFiltering:
    async def test_selected_monitors_filters_results(self, hass):
        client = _make_client(monitors=[HTTP_MONITOR_UP, PUSH_MONITOR_UP])
        coordinator = KuvaszCoordinator(
            hass,
            make_config_entry(hass),
            client,
            scan_interval=30,
            selected_monitors=["http_1"],
        )

        await coordinator.async_refresh()

        assert len(coordinator.data.monitors) == 1
        assert coordinator.data.monitors[0]["_type"] == "http"

    async def test_none_selected_monitors_shows_all(self, hass):
        client = _make_client(monitors=[HTTP_MONITOR_UP, PUSH_MONITOR_UP])
        coordinator = KuvaszCoordinator(
            hass,
            make_config_entry(hass),
            client,
            scan_interval=30,
            selected_monitors=None,
        )

        await coordinator.async_refresh()

        assert len(coordinator.data.monitors) == 2

    async def test_empty_selected_monitors_shows_nothing(self, hass):
        client = _make_client(monitors=[HTTP_MONITOR_UP, PUSH_MONITOR_UP])
        coordinator = KuvaszCoordinator(
            hass,
            make_config_entry(hass),
            client,
            scan_interval=30,
            selected_monitors=[],
        )

        await coordinator.async_refresh()

        assert coordinator.data.monitors == []

    async def test_unknown_monitor_key_is_ignored(self, hass):
        client = _make_client(monitors=[HTTP_MONITOR_UP, PUSH_MONITOR_UP])
        coordinator = KuvaszCoordinator(
            hass,
            make_config_entry(hass),
            client,
            scan_interval=30,
            selected_monitors=["http_1", "http_999"],
        )

        await coordinator.async_refresh()

        assert len(coordinator.data.monitors) == 1
        assert coordinator.data.monitors[0]["id"] == 1

    async def test_only_selected_monitors_get_stats_fetched(self, hass):
        client = _make_client(monitors=[HTTP_MONITOR_UP, PUSH_MONITOR_UP])
        coordinator = KuvaszCoordinator(
            hass,
            make_config_entry(hass),
            client,
            scan_interval=30,
            selected_monitors=["http_1"],
        )

        await coordinator.async_refresh()

        assert "http_1" in coordinator.data.stats
        assert "push_20" not in coordinator.data.stats


class TestIcmpCoordinator:
    async def test_icmp_stats_fetched(self, hass):
        client = _make_client(
            monitors=[ICMP_MONITOR_UP], stats={"icmp": ICMP_MONITOR_STATS}
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        stats = coordinator.data.monitor_stats("icmp", 30)
        assert stats["uptimeHistory"]["uptimeRatio"] == 0.9999
        assert stats["latencyStats"]["averageLatencyInMs"] == 10
        assert stats["packetLossStats"]["averagePacketLossPercentage"] == 0

    async def test_icmp_read_only_flag_from_settings(self, hass):
        from tests.conftest import SETTINGS_RESPONSE_READ_ONLY

        client = _make_client(
            monitors=[ICMP_MONITOR_UP], settings=SETTINGS_RESPONSE_READ_ONLY
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert "icmp" in coordinator.data.read_only_types

    async def test_icmp_not_read_only_by_default(self, hass):
        client = _make_client(monitors=[ICMP_MONITOR_UP])
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert "icmp" not in coordinator.data.read_only_types

    async def test_is_read_only_icmp(self, hass):
        client = _make_client(monitors=[])
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )
        await coordinator.async_refresh()
        coordinator.data.read_only_types = frozenset({"icmp"})

        assert coordinator.data.is_read_only("icmp") is True

    async def test_icmp_skipped_when_not_in_settings(self, hass):
        """Older instances without areIcmpMonitorsReadOnly skip ICMP monitors."""
        client = _make_client(
            monitors=[HTTP_MONITOR_UP, PUSH_MONITOR_UP],
            settings=SETTINGS_RESPONSE_NO_ICMP,
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.last_update_success is True
        assert _requested_type_keys(client) == {"http", "push"}
        assert "icmp" not in coordinator.data.read_only_types

    async def test_icmp_fetched_when_in_settings(self, hass):
        """Instances with areIcmpMonitorsReadOnly should fetch ICMP monitors."""
        client = _make_client(
            monitors=[HTTP_MONITOR_UP, ICMP_MONITOR_UP], settings=SETTINGS_RESPONSE
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert _requested_type_keys(client) == {
            "http",
            "push",
            "icmp",
            "tcp",
            "dns",
            "docker",
        }


class TestTcpCoordinator:
    async def test_tcp_stats_fetched(self, hass):
        client = _make_client(
            monitors=[TCP_MONITOR_UP], stats={"tcp": TCP_MONITOR_STATS}
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        stats = coordinator.data.monitor_stats("tcp", 40)
        assert stats["uptimeHistory"]["uptimeRatio"] == 0.9995
        assert stats["latencyStats"]["averageLatencyInMs"] == 15

    async def test_tcp_read_only_flag_from_settings(self, hass):
        from tests.conftest import SETTINGS_RESPONSE_READ_ONLY

        client = _make_client(
            monitors=[TCP_MONITOR_UP], settings=SETTINGS_RESPONSE_READ_ONLY
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert "tcp" in coordinator.data.read_only_types

    async def test_tcp_not_read_only_by_default(self, hass):
        client = _make_client(monitors=[TCP_MONITOR_UP])
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert "tcp" not in coordinator.data.read_only_types

    async def test_is_read_only_tcp(self, hass):
        client = _make_client(monitors=[])
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )
        await coordinator.async_refresh()
        coordinator.data.read_only_types = frozenset({"tcp"})

        assert coordinator.data.is_read_only("tcp") is True

    async def test_tcp_skipped_when_not_in_settings(self, hass):
        """An instance with ICMP but without TCP support still updates cleanly."""
        client = _make_client(
            monitors=[HTTP_MONITOR_UP, ICMP_MONITOR_UP],
            settings=SETTINGS_RESPONSE_NO_TCP,
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.last_update_success is True
        assert _requested_type_keys(client) == {"http", "push", "icmp"}
        assert "tcp" not in coordinator.data.read_only_types

    async def test_tcp_fetch_failure_fails_the_update(self, hass):
        """A supported type that errors is a real failure, not absent support.

        Swallowing it would drop every TCP monitor while the update still
        reported success, leaving the entities looking healthy but empty.
        """
        client = _make_client(
            monitors_error=KuvaszApiError("Failed to fetch tcp monitors: 503"),
            settings=SETTINGS_RESPONSE,
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.last_update_success is False

    async def test_tcp_fetched_when_in_settings(self, hass):
        """Instances with areTcpMonitorsReadOnly should fetch TCP monitors."""
        client = _make_client(
            monitors=[HTTP_MONITOR_UP, TCP_MONITOR_UP], settings=SETTINGS_RESPONSE
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert _requested_type_keys(client) == {
            "http",
            "push",
            "icmp",
            "tcp",
            "dns",
            "docker",
        }
        assert "tcp_40" in coordinator.data.stats


class TestDnsCoordinator:
    async def test_dns_stats_fetched(self, hass):
        client = _make_client(
            monitors=[DNS_MONITOR_UP], stats={"dns": DNS_MONITOR_STATS}
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        stats = coordinator.data.monitor_stats("dns", 50)
        assert stats["uptimeHistory"]["uptimeRatio"] == 0.9998
        assert stats["latencyStats"]["averageLatencyInMs"] == 12

    async def test_dns_read_only_flag_from_settings(self, hass):
        from tests.conftest import SETTINGS_RESPONSE_READ_ONLY

        client = _make_client(
            monitors=[DNS_MONITOR_UP], settings=SETTINGS_RESPONSE_READ_ONLY
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert "dns" in coordinator.data.read_only_types

    async def test_dns_not_read_only_by_default(self, hass):
        client = _make_client(monitors=[DNS_MONITOR_UP])
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert "dns" not in coordinator.data.read_only_types

    async def test_is_read_only_dns(self, hass):
        client = _make_client(monitors=[])
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )
        await coordinator.async_refresh()
        coordinator.data.read_only_types = frozenset({"dns"})

        assert coordinator.data.is_read_only("dns") is True

    async def test_dns_skipped_when_not_in_settings(self, hass):
        """A Kuvasz predating DNS monitors is never asked for /dns-monitors.

        This is the backward-compatibility guarantee: the endpoint 404s on
        those instances, so probing it would fail every refresh.
        """
        client = _make_client(
            monitors=[HTTP_MONITOR_UP, TCP_MONITOR_UP],
            settings=SETTINGS_RESPONSE_NO_DNS,
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.last_update_success is True
        assert _requested_type_keys(client) == {"http", "push", "icmp", "tcp"}
        assert "dns" not in coordinator.data.read_only_types

    async def test_dns_fetch_failure_fails_the_update(self, hass):
        """A supported type that errors is a real failure, not absent support."""
        client = _make_client(
            monitors_error=KuvaszApiError("Failed to fetch dns monitors: 503"),
            settings=SETTINGS_RESPONSE,
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.last_update_success is False

    async def test_dns_fetched_when_in_settings(self, hass):
        """Instances with areDnsMonitorsReadOnly should fetch DNS monitors."""
        client = _make_client(
            monitors=[HTTP_MONITOR_UP, DNS_MONITOR_UP], settings=SETTINGS_RESPONSE
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert _requested_type_keys(client) == {
            "http",
            "push",
            "icmp",
            "tcp",
            "dns",
            "docker",
        }
        assert "dns_50" in coordinator.data.stats


class TestDockerCoordinator:
    async def test_docker_stats_fetched(self, hass):
        client = _make_client(
            monitors=[DOCKER_MONITOR_UP], stats={"docker": DOCKER_MONITOR_STATS}
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        stats = coordinator.data.monitor_stats("docker", 60)
        assert stats["uptimeHistory"]["uptimeRatio"] == 0.9997
        assert stats["cpuStats"]["averageCpuUsagePercentage"] == 3.5
        assert stats["memoryStats"]["averageMemoryUsageBytes"] == 104857600

    async def test_docker_read_only_flag_from_settings(self, hass):
        from tests.conftest import SETTINGS_RESPONSE_READ_ONLY

        client = _make_client(
            monitors=[DOCKER_MONITOR_UP], settings=SETTINGS_RESPONSE_READ_ONLY
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert "docker" in coordinator.data.read_only_types

    async def test_docker_not_read_only_by_default(self, hass):
        client = _make_client(monitors=[DOCKER_MONITOR_UP])
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert "docker" not in coordinator.data.read_only_types

    async def test_is_read_only_docker(self, hass):
        client = _make_client(monitors=[])
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )
        await coordinator.async_refresh()
        coordinator.data.read_only_types = frozenset({"docker"})

        assert coordinator.data.is_read_only("docker") is True

    async def test_docker_skipped_when_not_in_settings(self, hass):
        """A Kuvasz predating Docker monitors is never asked for /docker-monitors.

        This is the backward-compatibility guarantee: the endpoint 404s on
        those instances, so probing it would fail every refresh.
        """
        client = _make_client(
            monitors=[HTTP_MONITOR_UP, DNS_MONITOR_UP],
            settings=SETTINGS_RESPONSE_NO_DOCKER,
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.last_update_success is True
        assert _requested_type_keys(client) == {"http", "push", "icmp", "tcp", "dns"}
        assert "docker" not in coordinator.data.read_only_types

    async def test_docker_fetch_failure_fails_the_update(self, hass):
        """A supported type that errors is a real failure, not absent support."""
        client = _make_client(
            monitors_error=KuvaszApiError("Failed to fetch docker monitors: 503"),
            settings=SETTINGS_RESPONSE,
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.last_update_success is False

    async def test_docker_fetched_when_in_settings(self, hass):
        """Instances with areDockerMonitorsReadOnly should fetch Docker monitors."""
        client = _make_client(
            monitors=[HTTP_MONITOR_UP, DOCKER_MONITOR_UP], settings=SETTINGS_RESPONSE
        )
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert "docker" in _requested_type_keys(client)
        assert "docker_60" in coordinator.data.stats


class TestConnectivity:
    async def test_connectivity_check_is_kept(self, hass):
        client = _make_client(monitors=[])
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.data.connectivity == SETTINGS_RESPONSE["connectivityCheck"]

    async def test_older_versions_report_no_connectivity(self, hass):
        client = _make_client(monitors=[], settings=SETTINGS_RESPONSE_NO_DOCKER)
        coordinator = KuvaszCoordinator(
            hass, make_config_entry(hass), client, scan_interval=30
        )

        await coordinator.async_refresh()

        assert coordinator.data.connectivity is None
