"""Tests for Kuvasz binary sensors."""

from unittest.mock import MagicMock

from homeassistant.components.binary_sensor.const import BinarySensorDeviceClass

from custom_components.kuvasz_uptime.api import KuvaszClient
from custom_components.kuvasz_uptime.const import DOMAIN
from custom_components.kuvasz_uptime.coordinator import (
    KuvaszCoordinator,
    KuvaszCoordinatorData,
)
from tests.conftest import (
    DNS_MONITOR_DOWN,
    DNS_MONITOR_UP,
    DOCKER_MONITOR_DOWN,
    DOCKER_MONITOR_UP,
    HTTP_MONITOR_DOWN,
    HTTP_MONITOR_NO_SSL,
    HTTP_MONITOR_UP,
    ICMP_MONITOR_DOWN,
    ICMP_MONITOR_UP,
    PUSH_MONITOR_UP,
    TCP_MONITOR_DOWN,
    TCP_MONITOR_UP,
    make_config_entry,
)


def _make_coordinator(hass, monitors, stats_map=None):
    client = MagicMock(spec=KuvaszClient)
    coordinator = KuvaszCoordinator(
        hass, make_config_entry(hass), client, scan_interval=30
    )
    coordinator.data = KuvaszCoordinatorData(
        monitors=monitors,
        stats=stats_map or {},
    )
    return coordinator


async def _setup_integration(hass, coordinator):
    entry = coordinator.config_entry
    entry.runtime_data = coordinator

    from custom_components.kuvasz_uptime.binary_sensor import async_setup_entry

    entities = []

    def async_add(ents):
        return entities.extend(ents)

    await async_setup_entry(hass, entry, async_add)
    return entities


class TestUptimeBinarySensor:
    async def test_http_monitor_up_is_on(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.is_on is True

    async def test_http_monitor_down_is_off(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_DOWN])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.is_on is False

    async def test_paused_uptime_status_is_not_up(self, hass):
        monitor = {**HTTP_MONITOR_UP, "uptimeStatus": "PAUSED"}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.is_on is False

    async def test_in_progress_uptime_status_is_not_up(self, hass):
        monitor = {**HTTP_MONITOR_UP, "uptimeStatus": "IN_PROGRESS"}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.is_on is False

    async def test_missing_uptime_status_returns_none(self, hass):
        monitor = {**HTTP_MONITOR_UP, "uptimeStatus": None}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.is_on is None

    async def test_push_monitor_creates_uptime_sensor(self, hass):
        coordinator = _make_coordinator(hass, [PUSH_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        # uptime + enabled = 2 entities for push monitors
        assert len(entities) == 2
        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.is_on is True

    async def test_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.unique_id == "kuvasz_uptime_test_entry_http_1_uptime_status"

    async def test_device_class_is_connectivity(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.device_class == BinarySensorDeviceClass.CONNECTIVITY

    async def test_device_info_uses_monitor_name(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.device_info["name"] == "My Website"
        assert (DOMAIN, "test_entry_http_1") in uptime.device_info["identifiers"]


class TestSslBinarySensor:
    async def test_ssl_sensor_created_when_ssl_check_enabled(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ssl_entities = [e for e in entities if "ssl" in e.unique_id]
        assert len(ssl_entities) == 1

    async def test_no_ssl_sensor_when_ssl_check_disabled(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_NO_SSL])
        entities = await _setup_integration(hass, coordinator)

        ssl_entities = [e for e in entities if "ssl" in e.unique_id]
        assert len(ssl_entities) == 0

    async def test_ssl_valid_is_off(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ssl = next(e for e in entities if "ssl" in e.unique_id)
        assert ssl.is_on is False

    async def test_ssl_invalid_is_on(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_DOWN])
        entities = await _setup_integration(hass, coordinator)

        ssl = next(e for e in entities if "ssl" in e.unique_id)
        assert ssl.is_on is True

    async def test_ssl_will_expire_is_off(self, hass):
        monitor = {**HTTP_MONITOR_UP, "sslStatus": "WILL_EXPIRE"}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        ssl = next(e for e in entities if "ssl" in e.unique_id)
        assert ssl.is_on is False

    async def test_ssl_none_status_returns_none(self, hass):
        monitor = {**HTTP_MONITOR_UP, "sslStatus": None}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        ssl = next(e for e in entities if "ssl" in e.unique_id)
        assert ssl.is_on is None

    async def test_ssl_extra_state_attributes(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ssl = next(e for e in entities if "ssl" in e.unique_id)
        attrs = ssl.extra_state_attributes
        assert attrs["ssl_status"] == "VALID"
        assert attrs["ssl_error"] is None
        assert attrs["ssl_expiry_threshold"] == 30
        assert attrs["ssl_status_started_at"] == "2024-01-01T00:00:00Z"
        assert attrs["last_ssl_check"] == "2024-01-01T01:00:00Z"
        assert attrs["next_ssl_check"] == "2024-01-01T01:01:00Z"
        assert attrs["ssl_valid_until"] == "2025-01-01T00:00:00Z"

    async def test_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ssl = next(e for e in entities if "ssl" in e.unique_id)
        assert ssl.unique_id == "kuvasz_uptime_test_entry_http_1_ssl_status"

    async def test_push_monitor_has_no_ssl_sensor(self, hass):
        coordinator = _make_coordinator(hass, [PUSH_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ssl_entities = [e for e in entities if "ssl" in e.unique_id]
        assert len(ssl_entities) == 0


class TestUptimeBinarySensorAttributes:
    async def test_http_uptime_attributes_common(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        attrs = uptime.extra_state_attributes
        assert attrs["failure_count_threshold"] == 1
        assert attrs["uptime_error"] is None
        assert attrs["uptime_status_started_at"] == "2024-01-01T00:00:00Z"
        assert attrs["last_uptime_check"] == "2024-01-01T01:00:00Z"
        assert attrs["created_at"] == "2024-01-01T00:00:00Z"
        assert attrs["updated_at"] is None

    async def test_http_uptime_attributes_http_specific(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        attrs = uptime.extra_state_attributes
        assert attrs["url"] == "https://example.com"
        assert attrs["next_uptime_check"] == "2024-01-01T01:01:00Z"
        assert attrs["uptime_check_interval"] == 60
        assert attrs["request_method"] == "GET"
        assert attrs["follow_redirects"] is True
        assert attrs["force_no_cache"] is False
        assert attrs["latency_history_enabled"] is True
        assert attrs["expected_status_codes"] == [200]
        assert attrs["response_time_threshold_millis"] is None
        assert attrs["expected_keyword"] is None
        assert attrs["expected_keyword_case_sensitive"] is False
        assert attrs["expected_keyword_negated"] is False

    async def test_http_uptime_hides_url_when_sensitive(self, hass):
        monitor = {**HTTP_MONITOR_UP, "sensitiveUrl": True}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert "url" not in uptime.extra_state_attributes

    async def test_push_uptime_attributes(self, hass):
        coordinator = _make_coordinator(hass, [PUSH_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        attrs = uptime.extra_state_attributes
        assert attrs["next_expected_heartbeat"] == "2024-01-01T01:05:00Z"
        assert attrs["heartbeat_interval"] == 300
        assert attrs["grace_period"] == 60
        assert attrs["failure_count_threshold"] == 1
        assert "url" not in attrs
        assert "request_method" not in attrs

    async def test_push_uptime_attributes_no_http_fields(self, hass):
        coordinator = _make_coordinator(hass, [PUSH_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        attrs = uptime.extra_state_attributes
        assert "uptime_check_interval" not in attrs
        assert "expected_status_codes" not in attrs


class TestEnabledBinarySensor:
    async def test_enabled_monitor_is_on(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        enabled = next(e for e in entities if "enabled" in e.unique_id)
        assert enabled.is_on is True

    async def test_disabled_monitor_is_off(self, hass):
        monitor = {**HTTP_MONITOR_UP, "enabled": False}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        enabled = next(e for e in entities if "enabled" in e.unique_id)
        assert enabled.is_on is False

    async def test_none_enabled_returns_none(self, hass):
        monitor = {**HTTP_MONITOR_UP, "enabled": None}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        enabled = next(e for e in entities if "enabled" in e.unique_id)
        assert enabled.is_on is None

    async def test_unique_id_format_http(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        enabled = next(e for e in entities if "enabled" in e.unique_id)
        assert enabled.unique_id == "kuvasz_uptime_test_entry_http_1_enabled"

    async def test_unique_id_format_push(self, hass):
        coordinator = _make_coordinator(hass, [PUSH_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        enabled = next(e for e in entities if "enabled" in e.unique_id)
        assert enabled.unique_id == "kuvasz_uptime_test_entry_push_20_enabled"

    async def test_created_for_every_monitor(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP, PUSH_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        enabled_entities = [e for e in entities if "enabled" in e.unique_id]
        assert len(enabled_entities) == 2


class TestMultipleMonitors:
    async def test_mixed_monitor_types_entity_count(self, hass):
        # HTTP (SSL enabled): 4 entities (uptime + enabled + ssl + maintenance)
        # Push: 2 entities (uptime + enabled; no maintenance state reported)
        # ICMP: 2 entities (uptime + enabled; no maintenance state reported)
        coordinator = _make_coordinator(
            hass, [HTTP_MONITOR_UP, PUSH_MONITOR_UP, ICMP_MONITOR_UP]
        )
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == 8

    async def test_entity_unique_ids_are_unique(self, hass):
        coordinator = _make_coordinator(
            hass, [HTTP_MONITOR_UP, HTTP_MONITOR_DOWN, PUSH_MONITOR_UP, ICMP_MONITOR_UP]
        )
        entities = await _setup_integration(hass, coordinator)
        ids = [e.unique_id for e in entities]
        assert len(ids) == len(set(ids))


class TestIcmpBinarySensor:
    async def test_icmp_monitor_up_is_on(self, hass):
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.is_on is True

    async def test_icmp_monitor_down_is_off(self, hass):
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_DOWN])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.is_on is False

    async def test_icmp_monitor_creates_uptime_and_enabled_sensors(self, hass):
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        assert len(entities) == 2

    async def test_icmp_monitor_has_no_ssl_sensor(self, hass):
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ssl_entities = [e for e in entities if "ssl" in e.unique_id]
        assert len(ssl_entities) == 0

    async def test_icmp_uptime_attributes(self, hass):
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        attrs = uptime.extra_state_attributes
        assert attrs["host"] == "192.168.1.1"
        assert attrs["next_uptime_check"] == "2024-01-01T01:01:00Z"
        assert attrs["uptime_check_interval"] == 60
        assert attrs["packet_count"] == 3
        assert attrs["timeout_seconds"] == 5
        assert attrs["packet_loss_threshold"] == 100
        assert attrs["metrics_history_enabled"] is True
        assert attrs["failure_count_threshold"] == 1
        assert "url" not in attrs
        assert "heartbeat_interval" not in attrs

    async def test_icmp_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.unique_id == "kuvasz_uptime_test_entry_icmp_30_uptime_status"


class TestTcpBinarySensor:
    async def test_tcp_monitor_up_is_on(self, hass):
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.is_on is True

    async def test_tcp_monitor_down_is_off(self, hass):
        coordinator = _make_coordinator(hass, [TCP_MONITOR_DOWN])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.is_on is False

    async def test_tcp_monitor_creates_uptime_enabled_and_maintenance_sensors(
        self, hass
    ):
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        assert len(entities) == 3

    async def test_tcp_monitor_has_no_ssl_sensor(self, hass):
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ssl_entities = [e for e in entities if "ssl" in e.unique_id]
        assert len(ssl_entities) == 0

    async def test_tcp_uptime_attributes(self, hass):
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        attrs = uptime.extra_state_attributes
        assert attrs["host"] == "192.168.1.2"
        assert attrs["port"] == 5432
        assert attrs["next_uptime_check"] == "2024-01-01T01:01:00Z"
        assert attrs["uptime_check_interval"] == 60
        assert attrs["timeout_ms"] == 5000
        assert attrs["latency_threshold_ms"] == 1000
        assert attrs["metrics_history_enabled"] is True
        assert attrs["failure_count_threshold"] == 1
        assert "url" not in attrs
        assert "packet_count" not in attrs

    async def test_tcp_latency_threshold_may_be_absent(self, hass):
        """latencyThresholdMs is nullable in the API."""
        monitor = {**TCP_MONITOR_UP, "latencyThresholdMs": None}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.extra_state_attributes["latency_threshold_ms"] is None

    async def test_tcp_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.unique_id == "kuvasz_uptime_test_entry_tcp_40_uptime_status"


class TestDnsBinarySensor:
    async def test_dns_monitor_up_is_on(self, hass):
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.is_on is True

    async def test_dns_monitor_down_is_off(self, hass):
        coordinator = _make_coordinator(hass, [DNS_MONITOR_DOWN])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.is_on is False

    async def test_dns_monitor_creates_uptime_enabled_and_maintenance_sensors(
        self, hass
    ):
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        assert len(entities) == 3

    async def test_dns_monitor_has_no_ssl_sensor(self, hass):
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ssl_entities = [e for e in entities if "ssl" in e.unique_id]
        assert len(ssl_entities) == 0

    async def test_dns_uptime_attributes(self, hass):
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        attrs = uptime.extra_state_attributes
        assert attrs["host"] == "example.com"
        assert attrs["resolver_host"] == "1.1.1.1"
        assert attrs["resolver_port"] == 53
        assert attrs["transport"] == "UDP"
        assert attrs["expected_response_code"] == "NOERROR"
        assert attrs["drift_detection_enabled"] is True
        assert attrs["drift_record_types"] == ["NS", "MX"]
        assert attrs["next_uptime_check"] == "2024-01-01T01:01:00Z"
        assert attrs["uptime_check_interval"] == 60
        assert attrs["timeout_ms"] == 5000
        assert attrs["latency_threshold_ms"] == 1000
        assert attrs["metrics_history_enabled"] is True
        assert attrs["failure_count_threshold"] == 1
        assert "url" not in attrs
        assert "port" not in attrs
        assert "packet_count" not in attrs

    async def test_dns_record_matchers_are_flattened(self, hass):
        """Matchers render as strings so templates can read them directly."""
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.extra_state_attributes["record_matchers"] == [
            "A CONTAINS 93.184.216.34",
            "MX EXACT 10 mail.example.com",
        ]

    async def test_dns_record_matchers_may_be_empty(self, hass):
        """An empty matcher list means a plain A lookup, not an error."""
        coordinator = _make_coordinator(hass, [DNS_MONITOR_DOWN])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.extra_state_attributes["record_matchers"] == []

    async def test_dns_record_matchers_tolerate_missing_keys(self, hass):
        """A matcher shape the integration does not know must not crash it."""
        monitor = {**DNS_MONITOR_UP, "recordMatchers": [{"recordType": "TXT"}, {}]}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.extra_state_attributes["record_matchers"] == ["TXT", ""]

    async def test_dns_nullable_fields_may_be_absent(self, hass):
        """resolverHost and latencyThresholdMs are nullable in the API."""
        coordinator = _make_coordinator(hass, [DNS_MONITOR_DOWN])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        attrs = uptime.extra_state_attributes
        assert attrs["resolver_host"] is None
        assert attrs["latency_threshold_ms"] is None

    async def test_dns_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.unique_id == "kuvasz_uptime_test_entry_dns_50_uptime_status"


class TestDockerBinarySensor:
    async def test_docker_monitor_up_is_on(self, hass):
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.is_on is True

    async def test_docker_monitor_down_is_off(self, hass):
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_DOWN])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.is_on is False

    async def test_docker_monitor_creates_uptime_enabled_and_maintenance_sensors(
        self, hass
    ):
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        assert len(entities) == 3

    async def test_docker_monitor_has_no_ssl_sensor(self, hass):
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ssl_entities = [e for e in entities if "ssl" in e.unique_id]
        assert len(ssl_entities) == 0

    async def test_docker_uptime_attributes(self, hass):
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        attrs = uptime.extra_state_attributes
        assert attrs["docker_host"] == "local"
        assert attrs["container"] == "postgres"
        assert attrs["image"] == "postgres:17"
        assert attrs["next_uptime_check"] == "2024-01-01T01:01:00Z"
        assert attrs["uptime_check_interval"] == 60
        assert attrs["timeout_ms"] == 5000
        assert attrs["metrics_history_enabled"] is True
        assert attrs["failure_count_threshold"] == 1
        assert "url" not in attrs
        assert "host" not in attrs
        assert "latency_threshold_ms" not in attrs

    async def test_docker_image_may_be_absent(self, hass):
        """image is null when the container could not be inspected."""
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_DOWN])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        attrs = uptime.extra_state_attributes
        assert attrs["image"] is None
        assert attrs["uptime_error"] == "No such container: postgres"

    async def test_docker_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        uptime = next(e for e in entities if "_uptime_status" in e.unique_id)
        assert uptime.unique_id == "kuvasz_uptime_test_entry_docker_60_uptime_status"


class TestRecorderExclusions:
    async def test_unrecorded_attributes_exist(self, hass):
        """Guard against typos: every excluded key must be a real attribute."""
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP, PUSH_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        unrecorded = {
            type(e): e._unrecorded_attributes  # noqa: SLF001
            for e in entities
        }
        for cls, keys in unrecorded.items():
            if not keys:
                continue
            produced = set().union(
                *(e.extra_state_attributes for e in entities if type(e) is cls)
            )
            assert keys <= produced, cls.__name__


class TestAvailability:
    async def test_unavailable_once_monitor_disappears(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert all(e.available for e in entities)

        coordinator.data = KuvaszCoordinatorData(monitors=[], stats={})

        assert not any(e.available for e in entities)

    async def test_unavailable_when_coordinator_fails(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        coordinator.last_update_success = False

        assert not any(e.available for e in entities)


def _entity(entities, key):
    return next(e for e in entities if e.unique_id.endswith(f"_{key}"))


async def _uptime_attrs(hass, monitor):
    coordinator = _make_coordinator(hass, [monitor])
    entities = await _setup_integration(hass, coordinator)
    return _entity(entities, "uptime_status").extra_state_attributes


class TestTargetAttributes:
    """`url`, `host` and `container` show the target with its meta values filled in."""

    async def test_rendered_url_wins_over_the_template(self, hass):
        attrs = await _uptime_attrs(hass, HTTP_MONITOR_UP)
        assert attrs["url"] == "https://example.com"
        assert "resolved_url" not in attrs

    async def test_unrenderable_url_falls_back_to_the_template(self, hass):
        attrs = await _uptime_attrs(hass, {**HTTP_MONITOR_UP, "resolvedUrl": None})
        assert attrs["url"] == "https://{{ metaValues.host }}"

    async def test_url_of_older_versions_is_shown_as_is(self, hass):
        monitor = {k: v for k, v in HTTP_MONITOR_UP.items() if k != "resolvedUrl"}
        monitor["url"] = "https://legacy.example.com"
        attrs = await _uptime_attrs(hass, monitor)
        assert attrs["url"] == "https://legacy.example.com"

    async def test_sensitive_url_stays_hidden_when_rendered(self, hass):
        attrs = await _uptime_attrs(hass, {**HTTP_MONITOR_UP, "sensitiveUrl": True})
        assert "url" not in attrs

    async def test_sensitive_url_hides_meta_values(self, hass):
        """A meta value can fill in the secret of a sensitive URL."""
        attrs = await _uptime_attrs(hass, {**HTTP_MONITOR_UP, "sensitiveUrl": True})
        assert "meta_values" not in attrs
        assert attrs["category"] == "Websites"

    async def test_rendered_host_wins_over_the_template(self, hass):
        monitor = {
            **TCP_MONITOR_UP,
            "host": "{{ metaValues.host }}",
            "resolvedHost": "db.example.com",
        }
        attrs = await _uptime_attrs(hass, monitor)
        assert attrs["host"] == "db.example.com"

    async def test_unrenderable_host_falls_back_to_the_template(self, hass):
        monitor = {**DNS_MONITOR_UP, "host": "{{ metaValues.x }}", "resolvedHost": None}
        attrs = await _uptime_attrs(hass, monitor)
        assert attrs["host"] == "{{ metaValues.x }}"

    async def test_host_of_older_versions_is_shown_as_is(self, hass):
        attrs = await _uptime_attrs(hass, ICMP_MONITOR_UP)
        assert attrs["host"] == "192.168.1.1"

    async def test_rendered_container_wins_over_the_template(self, hass):
        attrs = await _uptime_attrs(hass, DOCKER_MONITOR_UP)
        assert attrs["container"] == "postgres"

    async def test_unrenderable_container_falls_back_to_the_template(self, hass):
        attrs = await _uptime_attrs(
            hass, {**DOCKER_MONITOR_UP, "resolvedContainer": None}
        )
        assert attrs["container"] == "{{ metaValues.app }}"


class TestNewMonitorAttributes:
    async def test_display_name_category_and_meta_values(self, hass):
        attrs = await _uptime_attrs(hass, {**HTTP_MONITOR_UP, "displayName": "Shop"})
        assert attrs["display_name"] == "Shop"
        assert attrs["category"] == "Websites"
        assert attrs["meta_values"] == {"host": "example.com", "customer": "acme"}

    async def test_older_versions_report_none(self, hass):
        attrs = await _uptime_attrs(hass, PUSH_MONITOR_UP)
        assert attrs["display_name"] is None
        assert attrs["category"] is None
        assert attrs["meta_values"] is None
        assert attrs["heartbeat_history_enabled"] is None

    async def test_push_heartbeat_history(self, hass):
        attrs = await _uptime_attrs(
            hass, {**PUSH_MONITOR_UP, "heartbeatHistoryEnabled": True}
        )
        assert attrs["heartbeat_history_enabled"] is True

    async def test_dns_include_all_sections(self, hass):
        attrs = await _uptime_attrs(
            hass, {**DNS_MONITOR_UP, "includeAllSections": True}
        )
        assert attrs["include_all_sections"] is True

    async def test_docker_restart_details(self, hass):
        attrs = await _uptime_attrs(hass, DOCKER_MONITOR_UP)
        assert attrs["container_created_at"] == "2024-01-01T00:00:00Z"
        assert attrs["restart_alert_enabled"] is True


def _window(name, *, active, ends_at=None, next_start=None):
    return {"name": name, "active": active, "endsAt": ends_at, "nextStart": next_start}


async def _maintenance(hass, monitor):
    coordinator = _make_coordinator(hass, [monitor])
    entities = await _setup_integration(hass, coordinator)
    return _entity(entities, "in_maintenance")


class TestMaintenanceBinarySensor:
    async def test_not_created_for_older_versions(self, hass):
        coordinator = _make_coordinator(hass, [PUSH_MONITOR_UP, ICMP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert not [e for e in entities if "in_maintenance" in e.unique_id]

    async def test_on_during_an_active_window(self, hass):
        sensor = await _maintenance(hass, TCP_MONITOR_UP)
        assert sensor.unique_id == "kuvasz_uptime_test_entry_tcp_40_in_maintenance"
        assert sensor.entity_id == "binary_sensor.kuvasz_tcp_my_database_in_maintenance"
        assert sensor.is_on is True
        assert sensor.extra_state_attributes == {
            "active_windows": ["Database upgrade"],
            "ends_at": "2024-01-01T02:30:00+00:00",
            "next_start": "2024-01-02T03:00:00+00:00",
        }

    async def test_off_without_windows(self, hass):
        sensor = await _maintenance(hass, TCP_MONITOR_DOWN)
        assert sensor.is_on is False
        assert sensor.extra_state_attributes == {
            "active_windows": [],
            "ends_at": None,
            "next_start": None,
        }

    async def test_unknown_state(self, hass):
        sensor = await _maintenance(hass, {**TCP_MONITOR_UP, "inMaintenance": None})
        assert sensor.is_on is None

    async def test_ends_with_the_last_active_window(self, hass):
        windows = [
            _window("A", active=True, ends_at="2024-01-01T02:00:00Z"),
            # Later instant, written in another timezone.
            _window("B", active=True, ends_at="2024-01-01T04:00:00+02:00"),
            _window("C", active=True, ends_at="2024-01-01T01:30:00Z"),
        ]
        sensor = await _maintenance(
            hass, {**TCP_MONITOR_UP, "maintenanceWindows": windows}
        )
        attrs = sensor.extra_state_attributes
        assert attrs["active_windows"] == ["A", "B", "C"]
        assert attrs["ends_at"] == "2024-01-01T02:00:00+00:00"

    async def test_no_end_while_a_manual_window_runs(self, hass):
        windows = [
            _window("Timed", active=True, ends_at="2024-01-01T02:00:00Z"),
            _window("Manual", active=True),
        ]
        sensor = await _maintenance(
            hass, {**TCP_MONITOR_UP, "maintenanceWindows": windows}
        )
        assert sensor.extra_state_attributes["ends_at"] is None

    async def test_next_start_is_the_earliest(self, hass):
        windows = [
            _window("Weekly", active=False, next_start="2024-01-07T03:00:00Z"),
            _window("Nightly", active=False, next_start="2024-01-02T03:00:00Z"),
            _window("Done", active=False),
        ]
        sensor = await _maintenance(
            hass,
            {**TCP_MONITOR_UP, "inMaintenance": False, "maintenanceWindows": windows},
        )
        attrs = sensor.extra_state_attributes
        assert attrs["active_windows"] == []
        assert attrs["next_start"] == "2024-01-02T03:00:00+00:00"


CONNECTIVITY_UP = {
    "targets": ["1.1.1.1:53"],
    "state": "UP",
    "checksSuspended": False,
    "lastCheckedAt": "2024-01-01T01:00:00Z",
    "downSince": None,
    "lastError": None,
}


async def _connectivity_entities(hass, connectivity):
    coordinator = _make_coordinator(hass, [])
    coordinator.data = KuvaszCoordinatorData(
        monitors=[], stats={}, connectivity=connectivity
    )
    entities = await _setup_integration(hass, coordinator)
    return [e for e in entities if e.unique_id.endswith("_outbound_connectivity")]


class TestConnectivityBinarySensor:
    async def test_not_created_for_older_versions(self, hass):
        assert await _connectivity_entities(hass, None) == []

    async def test_on_while_connected(self, hass):
        (sensor,) = await _connectivity_entities(hass, CONNECTIVITY_UP)
        assert sensor.unique_id == "kuvasz_uptime_test_entry_outbound_connectivity"
        assert sensor.device_class == BinarySensorDeviceClass.CONNECTIVITY
        assert sensor.is_on is True
        assert sensor.extra_state_attributes == {
            "checks_suspended": False,
            "down_since": None,
            "last_error": None,
            "last_checked_at": "2024-01-01T01:00:00Z",
        }

    async def test_off_while_disconnected(self, hass):
        down = {
            **CONNECTIVITY_UP,
            "state": "DOWN",
            "checksSuspended": True,
            "downSince": "2024-01-01T00:55:00Z",
            "lastError": "Network is unreachable",
        }
        (sensor,) = await _connectivity_entities(hass, down)
        assert sensor.is_on is False
        attrs = sensor.extra_state_attributes
        assert attrs["checks_suspended"] is True
        assert attrs["down_since"] == "2024-01-01T00:55:00Z"
        assert attrs["last_error"] == "Network is unreachable"

    async def test_unknown_before_the_first_check(self, hass):
        (sensor,) = await _connectivity_entities(
            hass, {**CONNECTIVITY_UP, "state": "UNKNOWN"}
        )
        assert sensor.is_on is None

    async def test_belongs_to_the_server_device(self, hass):
        (sensor,) = await _connectivity_entities(hass, CONNECTIVITY_UP)
        assert sensor.device_info["identifiers"] == {(DOMAIN, "test_entry_server")}

    async def test_last_check_time_is_not_recorded(self, hass):
        (sensor,) = await _connectivity_entities(hass, CONNECTIVITY_UP)
        assert "last_checked_at" in sensor._unrecorded_attributes  # noqa: SLF001
