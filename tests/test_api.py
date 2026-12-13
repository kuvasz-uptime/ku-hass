"""Tests for the Kuvasz API client."""

import asyncio
from unittest.mock import patch

import aiohttp
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.kuvasz_uptime.api import (
    KuvaszApiError,
    KuvaszAuthError,
    KuvaszClient,
    KuvaszNotFoundError,
)
from custom_components.kuvasz_uptime.monitor_types import (
    MONITOR_TYPES,
    MONITOR_TYPES_BY_KEY,
)
from tests.conftest import (
    DNS_MONITOR_STATS,
    DNS_MONITOR_UP,
    DOCKER_MONITOR_STATS,
    DOCKER_MONITOR_UP,
    HTTP_MONITOR_DOWN,
    HTTP_MONITOR_STATS,
    HTTP_MONITOR_UP,
    ICMP_MONITOR_STATS,
    ICMP_MONITOR_UP,
    PUSH_MONITOR_STATS,
    PUSH_MONITOR_UP,
    SETTINGS_RESPONSE,
    TCP_MONITOR_STATS,
    TCP_MONITOR_UP,
)

BASE_URL = "http://kuvasz.local:8080"
API_KEY = "test-api-key-1234567"


def _page(items, page=1, total_pages=1):
    """Return a paged v3 list response."""
    return {
        "result": items,
        "page": page,
        "size": 500,
        "totalCount": len(items),
        "totalPages": total_pages,
    }


@pytest.fixture
def mock_api() -> AiohttpClientMocker:
    return AiohttpClientMocker()


async def _client(mock_api: AiohttpClientMocker, host: str, **kwargs):
    """Yield a KuvaszClient whose session is bound to mock_api."""
    session = mock_api.create_session(asyncio.get_running_loop())
    try:
        yield KuvaszClient(host=host, session=session, **kwargs)
    finally:
        await session.close()


@pytest.fixture
async def client(mock_api):
    async for c in _client(mock_api, BASE_URL, api_key=API_KEY):
        yield c


@pytest.fixture
async def client_no_key(mock_api):
    async for c in _client(mock_api, BASE_URL):
        yield c


class TestGetSettings:
    async def test_success(self, client, mock_api):
        mock_api.get(f"{BASE_URL}/api/v2/settings", json=SETTINGS_RESPONSE)
        result = await client.get_settings()
        assert result["app"]["editabilityState"]["areTcpMonitorsReadOnly"] is False

    async def test_raises_auth_error_on_401(self, client, mock_api):
        mock_api.get(f"{BASE_URL}/api/v2/settings", status=401)
        with pytest.raises(KuvaszAuthError):
            await client.get_settings()

    async def test_raises_api_error_on_500(self, client, mock_api):
        mock_api.get(f"{BASE_URL}/api/v2/settings", status=500)
        with pytest.raises(KuvaszApiError):
            await client.get_settings()

    async def test_raises_api_error_on_invalid_json(self, client, mock_api):
        mock_api.get(
            f"{BASE_URL}/api/v2/settings",
            text="{not json",
            headers={"Content-Type": "application/json"},
        )
        with pytest.raises(KuvaszApiError, match="Invalid JSON"):
            await client.get_settings()

    async def test_raises_api_error_on_timeout(self, client, mock_api):
        mock_api.get(f"{BASE_URL}/api/v2/settings", exc=TimeoutError())
        with pytest.raises(KuvaszApiError, match="timed out"):
            await client.get_settings()

    async def test_requests_use_bounded_timeout(self, mock_api):
        mock_api.get(f"{BASE_URL}/api/v2/settings", json=SETTINGS_RESPONSE)
        session = mock_api.create_session(asyncio.get_running_loop())
        try:
            with patch.object(session, "get", wraps=session.get) as spy:
                await KuvaszClient(host=BASE_URL, session=session).get_settings()
        finally:
            await session.close()
        assert spy.call_args.kwargs["timeout"].total == 10

    async def test_raises_api_error_on_connection_failure(self, client, mock_api):
        mock_api.get(
            f"{BASE_URL}/api/v2/settings",
            exc=aiohttp.ClientConnectionError(),
        )
        with pytest.raises(KuvaszApiError):
            await client.get_settings()


class TestGetMonitors:
    async def test_get_monitors(self, client, mock_api):
        mock_api.get(
            f"{BASE_URL}/api/v3/http-monitors",
            json=_page([HTTP_MONITOR_UP, HTTP_MONITOR_DOWN]),
        )
        result = await client.get_monitors(MONITOR_TYPES_BY_KEY["http"])
        assert len(result) == 2
        assert result[0]["id"] == 1
        assert result[1]["uptimeStatus"] == "DOWN"

    async def test_get_push_monitors(self, client, mock_api):
        mock_api.get(f"{BASE_URL}/api/v3/push-monitors", json=_page([PUSH_MONITOR_UP]))
        result = await client.get_monitors(MONITOR_TYPES_BY_KEY["push"])
        assert len(result) == 1
        assert result[0]["name"] == "My Cron Job"

    async def test_get_icmp_monitors(self, client, mock_api):
        mock_api.get(f"{BASE_URL}/api/v3/icmp-monitors", json=_page([ICMP_MONITOR_UP]))
        result = await client.get_monitors(MONITOR_TYPES_BY_KEY["icmp"])
        assert len(result) == 1
        assert result[0]["name"] == "My Server"

    async def test_get_tcp_monitors(self, client, mock_api):
        mock_api.get(f"{BASE_URL}/api/v3/tcp-monitors", json=_page([TCP_MONITOR_UP]))
        result = await client.get_monitors(MONITOR_TYPES_BY_KEY["tcp"])
        assert len(result) == 1
        assert result[0]["name"] == "My Database"
        assert result[0]["port"] == 5432

    async def test_get_dns_monitors(self, client, mock_api):
        mock_api.get(f"{BASE_URL}/api/v3/dns-monitors", json=_page([DNS_MONITOR_UP]))
        result = await client.get_monitors(MONITOR_TYPES_BY_KEY["dns"])
        assert len(result) == 1
        assert result[0]["name"] == "My Domain"
        assert result[0]["host"] == "example.com"

    async def test_get_docker_monitors(self, client, mock_api):
        mock_api.get(
            f"{BASE_URL}/api/v3/docker-monitors", json=_page([DOCKER_MONITOR_UP])
        )
        result = await client.get_monitors(MONITOR_TYPES_BY_KEY["docker"])
        assert len(result) == 1
        assert result[0]["name"] == "My Container"
        assert result[0]["resolvedContainer"] == "postgres"

    async def test_get_all_monitors_tags_type(self, client, mock_api):
        mock_api.get(f"{BASE_URL}/api/v3/http-monitors", json=_page([HTTP_MONITOR_UP]))
        mock_api.get(f"{BASE_URL}/api/v3/push-monitors", json=_page([PUSH_MONITOR_UP]))
        mock_api.get(f"{BASE_URL}/api/v3/icmp-monitors", json=_page([ICMP_MONITOR_UP]))
        mock_api.get(f"{BASE_URL}/api/v3/tcp-monitors", json=_page([TCP_MONITOR_UP]))
        mock_api.get(f"{BASE_URL}/api/v3/dns-monitors", json=_page([DNS_MONITOR_UP]))
        mock_api.get(
            f"{BASE_URL}/api/v3/docker-monitors", json=_page([DOCKER_MONITOR_UP])
        )
        result = await client.get_all_monitors(MONITOR_TYPES)

        types = {m["_type"] for m in result}
        assert types == {"http", "push", "icmp", "tcp", "dns", "docker"}
        assert len(result) == 6

    async def test_get_all_monitors_raises_if_any_request_fails(self, client, mock_api):
        mock_api.get(f"{BASE_URL}/api/v3/http-monitors", status=500)
        mock_api.get(f"{BASE_URL}/api/v3/push-monitors", json=_page([]))
        mock_api.get(f"{BASE_URL}/api/v3/icmp-monitors", json=_page([]))
        mock_api.get(f"{BASE_URL}/api/v3/tcp-monitors", json=_page([]))
        mock_api.get(f"{BASE_URL}/api/v3/dns-monitors", json=_page([]))
        mock_api.get(f"{BASE_URL}/api/v3/docker-monitors", json=_page([]))
        with pytest.raises(KuvaszApiError):
            await client.get_all_monitors(MONITOR_TYPES)

    @pytest.mark.parametrize("failing", ["icmp", "tcp", "dns", "docker"])
    async def test_get_all_monitors_raises_when_requested_type_fails(
        self, client, mock_api, failing
    ):
        """A type the caller asked for is supported, so its errors are real."""
        for key in ("http", "push", "icmp", "tcp", "dns", "docker"):
            path = f"{BASE_URL}{MONITOR_TYPES_BY_KEY[key].paged_api_path}"
            if key == failing:
                mock_api.get(path, status=503)
            else:
                mock_api.get(path, json=_page([]))

        with pytest.raises(KuvaszApiError, match=failing):
            await client.get_all_monitors(MONITOR_TYPES)

    async def test_get_all_monitors_only_fetches_given_types(self, client, mock_api):
        """Types the instance does not support are never probed."""
        mock_api.get(f"{BASE_URL}/api/v3/http-monitors", json=_page([HTTP_MONITOR_UP]))
        mock_api.get(f"{BASE_URL}/api/v3/push-monitors", json=_page([PUSH_MONITOR_UP]))
        legacy = tuple(m for m in MONITOR_TYPES if not m.optional)
        result = await client.get_all_monitors(legacy)

        types = {m["_type"] for m in result}
        assert types == {"http", "push"}
        called = [str(url) for _, url, _, _ in mock_api.mock_calls]
        assert not any(
            probe in url
            for url in called
            for probe in (
                "icmp-monitors",
                "tcp-monitors",
                "dns-monitors",
                "docker-monitors",
            )
        )

    async def test_get_all_monitors_keeps_auth_errors_distinct(self, client, mock_api):
        """Auth failures must stay recognizable so they can trigger reauth."""
        # A wrong key is rejected by v2 too, which tells it apart from an
        # instance that predates v3.
        mock_api.get(f"{BASE_URL}/api/v3/http-monitors", status=401)
        mock_api.get(f"{BASE_URL}/api/v2/http-monitors", status=401)
        mock_api.get(f"{BASE_URL}/api/v3/push-monitors", json=_page([]))
        legacy = tuple(m for m in MONITOR_TYPES if not m.optional)
        with pytest.raises(KuvaszAuthError):
            await client.get_all_monitors(legacy)

    async def test_get_all_monitors_auth_error_wins_over_other_failures(
        self, client, mock_api
    ):
        """A 401 on a later type must not be masked by an earlier type's error."""
        mock_api.get(f"{BASE_URL}/api/v3/http-monitors", status=503)
        mock_api.get(f"{BASE_URL}/api/v3/push-monitors", status=401)
        mock_api.get(f"{BASE_URL}/api/v2/push-monitors", status=401)
        legacy = tuple(m for m in MONITOR_TYPES if not m.optional)
        with pytest.raises(KuvaszAuthError):
            await client.get_all_monitors(legacy)

    async def test_get_all_monitors_empty_types(self, client, mock_api):
        assert await client.get_all_monitors(()) == []
        assert mock_api.mock_calls == []

    async def test_api_key_sent_as_header(self, client, mock_api):
        mock_api.get(f"{BASE_URL}/api/v3/http-monitors", json=_page([]))
        await client.get_monitors(MONITOR_TYPES_BY_KEY["http"])
        assert mock_api.mock_calls[0][3]["X-API-KEY"] == API_KEY

    async def test_no_api_key_header_when_key_is_omitted(self, client_no_key, mock_api):
        mock_api.get(f"{BASE_URL}/api/v3/http-monitors", json=_page([]))
        await client_no_key.get_monitors(MONITOR_TYPES_BY_KEY["http"])
        assert "X-API-KEY" not in mock_api.mock_calls[0][3]

    @pytest.mark.parametrize("key", ["http", "push", "icmp", "tcp", "dns", "docker"])
    async def test_get_monitors_raises_if_request_fails(self, client, mock_api, key):
        spec = MONITOR_TYPES_BY_KEY[key]
        mock_api.get(f"{BASE_URL}{spec.paged_api_path}", status=500)
        with pytest.raises(KuvaszApiError):
            await client.get_monitors(spec)


class TestPagedLists:
    """The v3 lists come in a single consistent page, with v2 as a fallback."""

    HTTP = MONITOR_TYPES_BY_KEY["http"]
    V3 = f"{BASE_URL}/api/v3/http-monitors"
    V2 = f"{BASE_URL}/api/v2/http-monitors"

    async def test_requests_a_large_page_sorted_by_id(self, client, mock_api):
        mock_api.get(self.V3, json=_page([HTTP_MONITOR_UP]))
        await client.get_monitors(self.HTTP)
        _, url, _, _ = mock_api.mock_calls[0]
        assert url.query == {
            "page": "1",
            "size": "500",
            "sortedBy": "ID",
            "sortOrder": "ASC",
        }

    async def test_longer_list_is_fetched_again_in_one_page(self, client, mock_api):
        """
        Pages are cut by offset, so walking them could skip a monitor.

        Instead, the whole list is asked for again in a single page, sized for
        the reported total plus room for monitors added meanwhile.
        """
        first = {**_page([HTTP_MONITOR_UP], total_pages=2), "totalCount": 600}
        whole = {**_page([HTTP_MONITOR_UP, HTTP_MONITOR_DOWN]), "totalCount": 600}
        mock_api.get(f"{self.V3}?size=1100", json=whole)
        mock_api.get(f"{self.V3}?size=500", json=first)

        result = await client.get_monitors(self.HTTP)

        assert [m["id"] for m in result] == [1, 2]
        sizes = [url.query["size"] for _, url, _, _ in mock_api.mock_calls]
        assert sizes == ["500", "1100"]
        assert all(url.query["page"] == "1" for _, url, _, _ in mock_api.mock_calls)

    async def test_list_that_still_does_not_fit_fails(self, client, mock_api):
        """Rather than a partial list, which would remove the devices left out."""
        mock_api.get(
            self.V3, json={**_page([HTTP_MONITOR_UP], total_pages=2), "totalCount": 9}
        )
        with pytest.raises(KuvaszApiError, match="single page"):
            await client.get_monitors(self.HTTP)

    async def test_no_monitors(self, client, mock_api):
        mock_api.get(self.V3, json=_page([], total_pages=0))
        assert await client.get_monitors(self.HTTP) == []

    async def test_unexpected_response_raises(self, client, mock_api):
        mock_api.get(self.V3, json=[HTTP_MONITOR_UP])
        with pytest.raises(KuvaszApiError, match="Unexpected response"):
            await client.get_monitors(self.HTTP)

    async def test_falls_back_to_v2_on_404(self, client, mock_api):
        mock_api.get(self.V3, status=404)
        mock_api.get(self.V2, json=[HTTP_MONITOR_UP, HTTP_MONITOR_DOWN])
        result = await client.get_monitors(self.HTTP)
        assert [m["id"] for m in result] == [1, 2]

    async def test_falls_back_to_v2_on_401_with_a_valid_key(self, client, mock_api):
        """Kuvasz answers an unrouted /api path with 401, as before 4.6.0's v3."""
        mock_api.get(self.V3, status=401)
        mock_api.get(self.V2, json=[HTTP_MONITOR_UP])
        result = await client.get_monitors(self.HTTP)
        assert [m["id"] for m in result] == [1]

    async def test_wrong_key_is_an_auth_error(self, client, mock_api):
        """When v2 rejects the key too, it is really wrong; nothing is remembered."""
        mock_api.get(self.V3, status=401)
        mock_api.get(self.V2, status=401)
        with pytest.raises(KuvaszAuthError):
            await client.get_monitors(self.HTTP)

        mock_api.clear_requests()
        mock_api.get(self.V3, json=_page([HTTP_MONITOR_UP]))
        assert [m["id"] for m in await client.get_monitors(self.HTTP)] == [1]

    @pytest.mark.parametrize("status", [401, 404])
    async def test_remembers_the_fallback(self, client, mock_api, status):
        """An older instance is only probed once, not on every poll."""
        mock_api.get(self.V3, status=status)
        mock_api.get(self.V2, json=[HTTP_MONITOR_UP])
        await client.get_monitors(self.HTTP)
        await client.get_monitors(self.HTTP)
        paths = [url.path for _, url, _, _ in mock_api.mock_calls]
        assert paths == [
            "/api/v3/http-monitors",
            "/api/v2/http-monitors",
            "/api/v2/http-monitors",
        ]

    @pytest.mark.parametrize(
        ("status", "error"), [(401, KuvaszAuthError), (404, KuvaszNotFoundError)]
    )
    async def test_no_fallback_once_v3_worked(self, client, mock_api, status, error):
        """Once the instance served v3, its errors are real (e.g. a revoked key)."""
        mock_api.get(self.V3, json=_page([HTTP_MONITOR_UP]))
        await client.get_monitors(self.HTTP)
        mock_api.clear_requests()
        mock_api.get(self.V3, status=status)
        mock_api.get(self.V2, json=[HTTP_MONITOR_UP])
        with pytest.raises(error):
            await client.get_monitors(self.HTTP)
        assert [url.path for _, url, _, _ in mock_api.mock_calls] == [
            "/api/v3/http-monitors"
        ]

    async def test_get_all_monitors_falls_back_for_every_type(self, client, mock_api):
        for spec in MONITOR_TYPES:
            mock_api.get(f"{BASE_URL}{spec.paged_api_path}", status=404)
        mock_api.get(f"{BASE_URL}/api/v2/http-monitors", json=[HTTP_MONITOR_UP])
        mock_api.get(f"{BASE_URL}/api/v2/push-monitors", json=[PUSH_MONITOR_UP])
        mock_api.get(f"{BASE_URL}/api/v2/icmp-monitors", json=[ICMP_MONITOR_UP])
        mock_api.get(f"{BASE_URL}/api/v2/tcp-monitors", json=[TCP_MONITOR_UP])
        mock_api.get(f"{BASE_URL}/api/v2/dns-monitors", json=[DNS_MONITOR_UP])
        mock_api.get(f"{BASE_URL}/api/v2/docker-monitors", json=[DOCKER_MONITOR_UP])
        result = await client.get_all_monitors(MONITOR_TYPES)
        assert {m["_type"] for m in result} == {
            "http",
            "push",
            "icmp",
            "tcp",
            "dns",
            "docker",
        }

    async def test_not_found_is_an_api_error(self, client, mock_api):
        """Stats of a monitor deleted meanwhile still fail like any API error."""
        mock_api.get(f"{BASE_URL}/api/v2/http-monitors/1/stats", status=404)
        with pytest.raises(KuvaszApiError):
            await client.get_monitor_stats(self.HTTP, 1, "P1D")


class TestGetStats:
    async def test_get_http_monitor_stats(self, client, mock_api):
        mock_api.get(
            f"{BASE_URL}/api/v2/http-monitors/1/stats?period=P1D",
            json=HTTP_MONITOR_STATS,
        )
        result = await client.get_monitor_stats(MONITOR_TYPES_BY_KEY["http"], 1, "P1D")
        assert result["uptimeHistory"]["uptimeRatio"] == 0.9987
        assert result["latencyStats"]["averageLatencyInMs"] == 123

    async def test_get_http_monitor_stats_custom_period(self, client, mock_api):
        mock_api.get(
            f"{BASE_URL}/api/v2/http-monitors/1/stats?period=P7D",
            json=HTTP_MONITOR_STATS,
        )
        result = await client.get_monitor_stats(MONITOR_TYPES_BY_KEY["http"], 1, "P7D")
        assert result["uptimeHistory"]["uptimeRatio"] == 0.9987

    async def test_get_push_monitor_stats(self, client, mock_api):
        mock_api.get(
            f"{BASE_URL}/api/v2/push-monitors/20/stats?period=P1D",
            json=PUSH_MONITOR_STATS,
        )
        result = await client.get_monitor_stats(MONITOR_TYPES_BY_KEY["push"], 20, "P1D")
        assert result["uptimeHistory"]["uptimeRatio"] is None

    async def test_get_icmp_monitor_stats(self, client, mock_api):
        mock_api.get(
            f"{BASE_URL}/api/v2/icmp-monitors/30/stats?period=P1D",
            json=ICMP_MONITOR_STATS,
        )
        result = await client.get_monitor_stats(MONITOR_TYPES_BY_KEY["icmp"], 30, "P1D")
        assert result["uptimeHistory"]["uptimeRatio"] == 0.9999
        assert result["latencyStats"]["averageLatencyInMs"] == 10
        assert result["packetLossStats"]["averagePacketLossPercentage"] == 0

    async def test_get_tcp_monitor_stats(self, client, mock_api):
        mock_api.get(
            f"{BASE_URL}/api/v2/tcp-monitors/40/stats?period=P1D",
            json=TCP_MONITOR_STATS,
        )
        result = await client.get_monitor_stats(MONITOR_TYPES_BY_KEY["tcp"], 40, "P1D")
        assert result["uptimeHistory"]["uptimeRatio"] == 0.9995
        assert result["latencyStats"]["averageLatencyInMs"] == 15

    async def test_get_dns_monitor_stats(self, client, mock_api):
        mock_api.get(
            f"{BASE_URL}/api/v2/dns-monitors/50/stats?period=P1D",
            json=DNS_MONITOR_STATS,
        )
        result = await client.get_monitor_stats(MONITOR_TYPES_BY_KEY["dns"], 50, "P1D")
        assert result["uptimeHistory"]["uptimeRatio"] == 0.9998
        assert result["latencyStats"]["averageLatencyInMs"] == 12

    async def test_get_docker_monitor_stats(self, client, mock_api):
        mock_api.get(
            f"{BASE_URL}/api/v2/docker-monitors/60/stats?period=P1D",
            json=DOCKER_MONITOR_STATS,
        )
        result = await client.get_monitor_stats(
            MONITOR_TYPES_BY_KEY["docker"], 60, "P1D"
        )
        assert result["uptimeHistory"]["uptimeRatio"] == 0.9997
        assert result["cpuStats"]["averageCpuUsagePercentage"] == 3.5
        assert result["memoryStats"]["averageMemoryUsageBytes"] == 104857600

    async def test_trailing_slash_stripped_from_host(self, mock_api):
        mock_api.get(f"{BASE_URL}/api/v2/settings", json=SETTINGS_RESPONSE)
        async for client in _client(mock_api, f"{BASE_URL}/", api_key=API_KEY):
            assert await client.get_settings() == SETTINGS_RESPONSE


class TestPatchMonitor:
    URL = f"{BASE_URL}/api/v2/http-monitors/1"

    async def test_sends_fields_as_json(self, client, mock_api):
        mock_api.patch(self.URL, status=200)
        await client.patch_monitor(MONITOR_TYPES_BY_KEY["http"], 1, {"enabled": False})

        method, url, data, headers = mock_api.mock_calls[0]
        assert method == "PATCH"
        assert str(url) == self.URL
        assert data == {"enabled": False}
        assert headers["X-API-KEY"] == API_KEY

    async def test_raises_auth_error_on_401(self, client, mock_api):
        mock_api.patch(self.URL, status=401)
        with pytest.raises(KuvaszAuthError):
            await client.patch_monitor(MONITOR_TYPES_BY_KEY["http"], 1, {})

    async def test_raises_api_error_on_400(self, client, mock_api):
        mock_api.patch(self.URL, status=400)
        with pytest.raises(KuvaszApiError, match="400"):
            await client.patch_monitor(MONITOR_TYPES_BY_KEY["http"], 1, {})

    async def test_raises_api_error_on_connection_failure(self, client, mock_api):
        mock_api.patch(self.URL, exc=aiohttp.ClientConnectionError())
        with pytest.raises(KuvaszApiError, match="Connection error"):
            await client.patch_monitor(MONITOR_TYPES_BY_KEY["http"], 1, {})

    async def test_raises_api_error_on_timeout(self, client, mock_api):
        mock_api.patch(self.URL, exc=TimeoutError())
        with pytest.raises(KuvaszApiError, match="timed out"):
            await client.patch_monitor(MONITOR_TYPES_BY_KEY["http"], 1, {})
