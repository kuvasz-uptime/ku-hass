"""Tests for Kuvasz enabled switch."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.kuvasz_uptime.api import (
    KuvaszApiError,
    KuvaszAuthError,
    KuvaszClient,
)
from custom_components.kuvasz_uptime.const import DOMAIN
from custom_components.kuvasz_uptime.coordinator import (
    KuvaszCoordinator,
    KuvaszCoordinatorData,
)
from custom_components.kuvasz_uptime.monitor_types import MONITOR_TYPES_BY_KEY
from tests.conftest import (
    DNS_MONITOR_UP,
    DOCKER_MONITOR_UP,
    HTTP_MONITOR_UP,
    ICMP_MONITOR_UP,
    PUSH_MONITOR_UP,
    TCP_MONITOR_UP,
    make_config_entry,
)


def _make_coordinator(hass, monitors, *, read_only_types=frozenset()):
    client = MagicMock(spec=KuvaszClient)
    client.patch_monitor = AsyncMock()
    coordinator = KuvaszCoordinator(
        hass, make_config_entry(hass), client, scan_interval=30
    )
    coordinator.data = KuvaszCoordinatorData(
        monitors=monitors,
        stats={},
        read_only_types=frozenset(read_only_types),
    )
    return coordinator


async def _setup_integration(hass, coordinator):
    entry = coordinator.config_entry
    entry.runtime_data = coordinator

    from custom_components.kuvasz_uptime.switch import async_setup_entry

    entities = []
    await async_setup_entry(hass, entry, entities.extend)
    return entities


class TestEnabledSwitch:
    async def test_enabled_monitor_is_on(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        assert entities[0].is_on is True

    async def test_disabled_monitor_is_off(self, hass):
        monitor = {**HTTP_MONITOR_UP, "enabled": False}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        assert entities[0].is_on is False

    async def test_none_enabled_returns_none(self, hass):
        monitor = {**HTTP_MONITOR_UP, "enabled": None}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        assert entities[0].is_on is None

    async def test_unique_id_http(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert entities[0].unique_id == "kuvasz_uptime_test_entry_http_1_enabled_switch"

    async def test_unique_id_push(self, hass):
        coordinator = _make_coordinator(hass, [PUSH_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert (
            entities[0].unique_id == "kuvasz_uptime_test_entry_push_20_enabled_switch"
        )

    async def test_one_switch_per_writable_monitor(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP, PUSH_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == 2

    async def test_no_switch_when_http_read_only(self, hass):
        coordinator = _make_coordinator(
            hass, [HTTP_MONITOR_UP], read_only_types={"http"}
        )
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == 0

    async def test_no_switch_when_push_read_only(self, hass):
        coordinator = _make_coordinator(
            hass, [PUSH_MONITOR_UP], read_only_types={"push"}
        )
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == 0

    async def test_read_only_flags_are_per_type(self, hass):
        coordinator = _make_coordinator(
            hass,
            [HTTP_MONITOR_UP, PUSH_MONITOR_UP],
            read_only_types={"http"},
        )
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == 1
        assert "push" in entities[0].unique_id


class TestEnabledSwitchActions:
    async def test_turn_on_patches_http_monitor(self, hass):
        coordinator = _make_coordinator(hass, [{**HTTP_MONITOR_UP, "enabled": False}])
        coordinator.async_request_refresh = AsyncMock()
        entities = await _setup_integration(hass, coordinator)

        await entities[0].async_turn_on()

        coordinator.client.patch_monitor.assert_awaited_once_with(
            MONITOR_TYPES_BY_KEY["http"], 1, {"enabled": True}
        )
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_turn_off_patches_http_monitor(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        coordinator.async_request_refresh = AsyncMock()
        entities = await _setup_integration(hass, coordinator)

        await entities[0].async_turn_off()

        coordinator.client.patch_monitor.assert_awaited_once_with(
            MONITOR_TYPES_BY_KEY["http"], 1, {"enabled": False}
        )
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_turn_on_patches_push_monitor(self, hass):
        coordinator = _make_coordinator(hass, [{**PUSH_MONITOR_UP, "enabled": False}])
        coordinator.async_request_refresh = AsyncMock()
        entities = await _setup_integration(hass, coordinator)

        await entities[0].async_turn_on()

        coordinator.client.patch_monitor.assert_awaited_once_with(
            MONITOR_TYPES_BY_KEY["push"], 20, {"enabled": True}
        )
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_turn_off_patches_push_monitor(self, hass):
        coordinator = _make_coordinator(hass, [PUSH_MONITOR_UP])
        coordinator.async_request_refresh = AsyncMock()
        entities = await _setup_integration(hass, coordinator)

        await entities[0].async_turn_off()

        coordinator.client.patch_monitor.assert_awaited_once_with(
            MONITOR_TYPES_BY_KEY["push"], 20, {"enabled": False}
        )
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_turn_on_patches_icmp_monitor(self, hass):
        coordinator = _make_coordinator(hass, [{**ICMP_MONITOR_UP, "enabled": False}])
        coordinator.async_request_refresh = AsyncMock()
        entities = await _setup_integration(hass, coordinator)

        await entities[0].async_turn_on()

        coordinator.client.patch_monitor.assert_awaited_once_with(
            MONITOR_TYPES_BY_KEY["icmp"], 30, {"enabled": True}
        )
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_turn_off_patches_icmp_monitor(self, hass):
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_UP])
        coordinator.async_request_refresh = AsyncMock()
        entities = await _setup_integration(hass, coordinator)

        await entities[0].async_turn_off()

        coordinator.client.patch_monitor.assert_awaited_once_with(
            MONITOR_TYPES_BY_KEY["icmp"], 30, {"enabled": False}
        )
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_no_switch_when_icmp_read_only(self, hass):
        coordinator = _make_coordinator(
            hass, [ICMP_MONITOR_UP], read_only_types={"icmp"}
        )
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == 0

    async def test_icmp_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert (
            entities[0].unique_id == "kuvasz_uptime_test_entry_icmp_30_enabled_switch"
        )


class TestTcpSwitch:
    async def test_turn_on_patches_tcp_monitor(self, hass):
        coordinator = _make_coordinator(hass, [{**TCP_MONITOR_UP, "enabled": False}])
        coordinator.async_request_refresh = AsyncMock()
        entities = await _setup_integration(hass, coordinator)

        await entities[0].async_turn_on()

        coordinator.client.patch_monitor.assert_awaited_once_with(
            MONITOR_TYPES_BY_KEY["tcp"], 40, {"enabled": True}
        )
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_turn_off_patches_tcp_monitor(self, hass):
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP])
        coordinator.async_request_refresh = AsyncMock()
        entities = await _setup_integration(hass, coordinator)

        await entities[0].async_turn_off()

        coordinator.client.patch_monitor.assert_awaited_once_with(
            MONITOR_TYPES_BY_KEY["tcp"], 40, {"enabled": False}
        )
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_no_switch_when_tcp_read_only(self, hass):
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP], read_only_types={"tcp"})
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == 0

    async def test_tcp_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert entities[0].unique_id == "kuvasz_uptime_test_entry_tcp_40_enabled_switch"


class TestDnsSwitch:
    async def test_turn_on_patches_dns_monitor(self, hass):
        coordinator = _make_coordinator(hass, [{**DNS_MONITOR_UP, "enabled": False}])
        coordinator.async_request_refresh = AsyncMock()
        entities = await _setup_integration(hass, coordinator)

        await entities[0].async_turn_on()

        coordinator.client.patch_monitor.assert_awaited_once_with(
            MONITOR_TYPES_BY_KEY["dns"], 50, {"enabled": True}
        )
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_turn_off_patches_dns_monitor(self, hass):
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP])
        coordinator.async_request_refresh = AsyncMock()
        entities = await _setup_integration(hass, coordinator)

        await entities[0].async_turn_off()

        coordinator.client.patch_monitor.assert_awaited_once_with(
            MONITOR_TYPES_BY_KEY["dns"], 50, {"enabled": False}
        )
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_no_switch_when_dns_read_only(self, hass):
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP], read_only_types={"dns"})
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == 0

    async def test_dns_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert entities[0].unique_id == "kuvasz_uptime_test_entry_dns_50_enabled_switch"


class TestDockerSwitch:
    async def test_turn_on_patches_docker_monitor(self, hass):
        coordinator = _make_coordinator(hass, [{**DOCKER_MONITOR_UP, "enabled": False}])
        coordinator.async_request_refresh = AsyncMock()
        entities = await _setup_integration(hass, coordinator)

        await entities[0].async_turn_on()

        coordinator.client.patch_monitor.assert_awaited_once_with(
            MONITOR_TYPES_BY_KEY["docker"], 60, {"enabled": True}
        )
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_turn_off_patches_docker_monitor(self, hass):
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP])
        coordinator.async_request_refresh = AsyncMock()
        entities = await _setup_integration(hass, coordinator)

        await entities[0].async_turn_off()

        coordinator.client.patch_monitor.assert_awaited_once_with(
            MONITOR_TYPES_BY_KEY["docker"], 60, {"enabled": False}
        )
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_no_switch_when_docker_read_only(self, hass):
        coordinator = _make_coordinator(
            hass, [DOCKER_MONITOR_UP], read_only_types={"docker"}
        )
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == 0

    async def test_docker_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert (
            entities[0].unique_id == "kuvasz_uptime_test_entry_docker_60_enabled_switch"
        )


class TestEnabledSwitchShowsChangesAtOnce:
    """A refresh within the coordinator's cooldown is delayed by seconds."""

    async def test_switching_off_and_back_on_shows_each_state(self, hass):
        coordinator = _make_coordinator(hass, [{**DNS_MONITOR_UP}])
        # The refreshes are delayed, as they are within the cooldown.
        coordinator.async_request_refresh = AsyncMock()
        (switch,) = await _setup_integration(hass, coordinator)

        await switch.async_turn_off()
        assert switch.is_on is False
        await switch.async_turn_on()
        assert switch.is_on is True

    async def test_change_reaches_every_entity_of_the_monitor(self, hass):
        coordinator = _make_coordinator(hass, [{**DNS_MONITOR_UP}])
        coordinator.async_request_refresh = AsyncMock()
        listener = MagicMock()
        coordinator.async_add_listener(listener)
        (switch,) = await _setup_integration(hass, coordinator)

        await switch.async_turn_off()

        assert coordinator.data.monitor("dns", 50)["enabled"] is False
        assert coordinator.data.monitors[0]["enabled"] is False
        listener.assert_called()
        coordinator.async_request_refresh.assert_awaited_once()

    async def test_fetched_data_is_not_changed(self, hass):
        """The monitor is replaced, not edited, so earlier data stays as it was."""
        fetched = {**DNS_MONITOR_UP}
        coordinator = _make_coordinator(hass, [fetched])
        coordinator.async_request_refresh = AsyncMock()
        (switch,) = await _setup_integration(hass, coordinator)

        await switch.async_turn_off()

        assert fetched["enabled"] is True
        assert DNS_MONITOR_UP["enabled"] is True

    async def test_other_monitors_are_untouched(self, hass):
        coordinator = _make_coordinator(hass, [{**DNS_MONITOR_UP}, {**TCP_MONITOR_UP}])
        coordinator.async_request_refresh = AsyncMock()
        switches = await _setup_integration(hass, coordinator)
        dns = next(s for s in switches if "_dns_" in s.unique_id)

        await dns.async_turn_off()

        assert coordinator.data.monitor("tcp", 40)["enabled"] is True


class TestEnabledSwitchErrors:
    @pytest.mark.parametrize(
        ("action", "translation_key"),
        [("async_turn_on", "enable_failed"), ("async_turn_off", "disable_failed")],
    )
    async def test_api_error_raises_home_assistant_error(
        self, hass, action, translation_key
    ):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        coordinator.client.patch_monitor = AsyncMock(
            side_effect=KuvaszApiError("API error 500")
        )
        coordinator.async_request_refresh = AsyncMock()
        entities = await _setup_integration(hass, coordinator)

        with pytest.raises(HomeAssistantError) as exc_info:
            await getattr(entities[0], action)()

        assert exc_info.value.translation_domain == DOMAIN
        assert exc_info.value.translation_key == translation_key
        assert exc_info.value.translation_placeholders == {
            "monitor": "My Website",
            "error": "API error 500",
        }
        coordinator.async_request_refresh.assert_not_awaited()
        # A change Kuvasz rejected isn't shown.
        assert entities[0].is_on is True

    async def test_auth_error_starts_reauth(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        coordinator.client.patch_monitor = AsyncMock(
            side_effect=KuvaszAuthError("Invalid API key")
        )
        entities = await _setup_integration(hass, coordinator)

        with pytest.raises(HomeAssistantError):
            await entities[0].async_turn_off()
        await hass.async_block_till_done()

        flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
        assert [flow["context"]["source"] for flow in flows] == ["reauth"]

    async def test_other_errors_do_not_start_reauth(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        coordinator.client.patch_monitor = AsyncMock(
            side_effect=KuvaszApiError("API error 500")
        )
        entities = await _setup_integration(hass, coordinator)

        with pytest.raises(HomeAssistantError):
            await entities[0].async_turn_off()
        await hass.async_block_till_done()

        assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []
