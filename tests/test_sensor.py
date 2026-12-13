"""Tests for Kuvasz sensors."""

from datetime import datetime
from unittest.mock import MagicMock

import pytest
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfInformation

from custom_components.kuvasz_uptime.api import KuvaszClient
from custom_components.kuvasz_uptime.coordinator import (
    KuvaszCoordinator,
    KuvaszCoordinatorData,
)
from tests.conftest import (
    DNS_MONITOR_STATS,
    DNS_MONITOR_UP,
    DOCKER_MONITOR_STATS,
    DOCKER_MONITOR_UP,
    HTTP_MONITOR_DOWN,
    HTTP_MONITOR_NO_SSL,
    HTTP_MONITOR_STATS,
    HTTP_MONITOR_STATS_NO_LATENCY,
    HTTP_MONITOR_UP,
    ICMP_MONITOR_STATS,
    ICMP_MONITOR_UP,
    PUSH_MONITOR_STATS,
    PUSH_MONITOR_UP,
    TCP_MONITOR_STATS,
    TCP_MONITOR_UP,
    make_config_entry,
)

# Entity counts per monitor type (from sensor.py only):
#   HTTP with SSL:           uptime_pct, avg_response, ssl_valid_until (3)
#   HTTP without SSL:        uptime_pct, avg_response (2)
#   Push:                    uptime_pct, last_heartbeat (2)
#   ICMP (metrics on):       uptime_pct, avg_response, avg_pkt_loss (3)
#   ICMP (metrics disabled): uptime_pct (1)
#   TCP (metrics on):        uptime_pct, avg_response (2)
#   TCP (metrics disabled):  uptime_pct (1)
#   DNS (metrics on):        uptime_pct, avg_response (2)
#   DNS (metrics disabled):  uptime_pct (1)
#   Docker (metrics on):     uptime_pct, avg_cpu, avg_memory, restart_count (4)
#   Docker (metrics off):    uptime_pct, restart_count (2)
HTTP_SSL_SENSOR_COUNT = 3
HTTP_NO_SSL_SENSOR_COUNT = 2
PUSH_SENSOR_COUNT = 2
ICMP_METRICS_SENSOR_COUNT = 3
ICMP_NO_METRICS_SENSOR_COUNT = 1
TCP_METRICS_SENSOR_COUNT = 2
TCP_NO_METRICS_SENSOR_COUNT = 1
DNS_METRICS_SENSOR_COUNT = 2
DNS_NO_METRICS_SENSOR_COUNT = 1
DOCKER_METRICS_SENSOR_COUNT = 4
DOCKER_NO_METRICS_SENSOR_COUNT = 2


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

    from custom_components.kuvasz_uptime.sensor import async_setup_entry

    entities = []

    def async_add(ents):
        return entities.extend(ents)

    await async_setup_entry(hass, entry, async_add)
    return entities


class TestUptimePercentageSensor:
    async def test_http_monitor_uptime_percentage(self, hass):
        stats = {"http_1": HTTP_MONITOR_STATS}
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        pct = next(e for e in entities if "uptime_ratio" in e.unique_id)
        assert pct.native_value == pytest.approx(99.87, abs=0.001)

    async def test_uptime_ratio_of_1_gives_100_percent(self, hass):
        stats = {"push_20": {"uptimeHistory": {"uptimeRatio": 1.0}}}
        coordinator = _make_coordinator(hass, [PUSH_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        pct = next(e for e in entities if "uptime_ratio" in e.unique_id)
        assert pct.native_value == pytest.approx(100.0)

    async def test_uptime_ratio_none_returns_none(self, hass):
        stats = {"push_20": PUSH_MONITOR_STATS}
        coordinator = _make_coordinator(hass, [PUSH_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        pct = next(e for e in entities if "uptime_ratio" in e.unique_id)
        assert pct.native_value is None

    async def test_missing_stats_returns_none(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP], stats_map={})
        entities = await _setup_integration(hass, coordinator)

        pct = next(e for e in entities if "uptime_ratio" in e.unique_id)
        assert pct.native_value is None

    async def test_unit_is_percentage(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        pct = next(e for e in entities if "uptime_ratio" in e.unique_id)
        assert pct.native_unit_of_measurement == PERCENTAGE

    async def test_state_class_is_measurement(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        pct = next(e for e in entities if "uptime_ratio" in e.unique_id)
        assert pct.state_class == SensorStateClass.MEASUREMENT

    async def test_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        pct = next(e for e in entities if "uptime_ratio" in e.unique_id)
        assert pct.unique_id == "kuvasz_uptime_test_entry_http_1_uptime_ratio"

    async def test_uptime_created_for_all_monitor_types(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP, PUSH_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        pct_sensors = [e for e in entities if "uptime_ratio" in e.unique_id]
        assert len(pct_sensors) == 2


class TestAvgResponseTimeSensor:
    async def test_http_monitor_avg_response_time(self, hass):
        stats = {"http_1": HTTP_MONITOR_STATS}
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        rt = next(e for e in entities if "average_latency_in_ms" in e.unique_id)
        assert rt.native_value == 123

    async def test_no_latency_stats_returns_none(self, hass):
        stats = {"http_2": HTTP_MONITOR_STATS_NO_LATENCY}
        monitor = {**HTTP_MONITOR_DOWN, "id": 2}
        coordinator = _make_coordinator(hass, [monitor], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        rt = next(e for e in entities if "average_latency_in_ms" in e.unique_id)
        assert rt.native_value is None

    async def test_missing_stats_returns_none(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP], stats_map={})
        entities = await _setup_integration(hass, coordinator)

        rt = next(e for e in entities if "average_latency_in_ms" in e.unique_id)
        assert rt.native_value is None

    async def test_device_class_is_duration(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        rt = next(e for e in entities if "average_latency_in_ms" in e.unique_id)
        assert rt.device_class == SensorDeviceClass.DURATION

    async def test_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        rt = next(e for e in entities if "average_latency_in_ms" in e.unique_id)
        assert rt.unique_id == "kuvasz_uptime_test_entry_http_1_average_latency_in_ms"

    async def test_only_created_for_http_monitors(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP, PUSH_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        rt_sensors = [e for e in entities if "average_latency_in_ms" in e.unique_id]
        assert len(rt_sensors) == 1
        assert "http" in rt_sensors[0].unique_id

    async def test_not_created_when_latency_history_disabled(self, hass):
        monitor = {**HTTP_MONITOR_UP, "latencyHistoryEnabled": False}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        rt_sensors = [e for e in entities if "average_latency_in_ms" in e.unique_id]
        assert len(rt_sensors) == 0


class TestTimestampSensors:
    async def test_http_monitor_with_ssl_creates_ssl_valid_until_sensor(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ts_ids = {
            e.unique_id
            for e in entities
            if e.device_class == SensorDeviceClass.TIMESTAMP
        }
        assert len(ts_ids) == 1
        assert any("ssl_valid_until" in uid for uid in ts_ids)

    async def test_http_monitor_no_ssl_has_no_timestamp_sensors(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_NO_SSL])
        entities = await _setup_integration(hass, coordinator)

        ts_entities = [
            e for e in entities if e.device_class == SensorDeviceClass.TIMESTAMP
        ]
        assert len(ts_entities) == 0

    async def test_push_monitor_creates_last_heartbeat_sensor(self, hass):
        coordinator = _make_coordinator(hass, [PUSH_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ts_entities = [
            e for e in entities if e.device_class == SensorDeviceClass.TIMESTAMP
        ]
        ts_keys = [e.unique_id for e in ts_entities]
        assert len(ts_entities) == 1
        assert any("last_heartbeat" in uid for uid in ts_keys)

    async def test_ssl_expires_sensor_value(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ssl_exp = next(e for e in entities if "ssl_valid_until" in e.unique_id)
        assert ssl_exp.native_value == datetime.fromisoformat("2025-01-01T00:00:00Z")

    async def test_ssl_expires_sensor_returns_none_for_null_field(self, hass):
        monitor = {**HTTP_MONITOR_UP, "sslValidUntil": None}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        ssl_exp = next(e for e in entities if "ssl_valid_until" in e.unique_id)
        assert ssl_exp.native_value is None

    async def test_push_last_heartbeat_sensor_value(self, hass):
        coordinator = _make_coordinator(hass, [PUSH_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        heartbeat = next(e for e in entities if "last_heartbeat" in e.unique_id)
        assert heartbeat.native_value == datetime.fromisoformat("2024-01-01T01:00:00Z")

    @pytest.mark.parametrize(
        "raw",
        [
            "not-a-timestamp",
            # No offset: the zone is unknown, and HA rejects naive timestamps.
            "2024-01-01T01:00:00",
        ],
    )
    async def test_malformed_timestamp_reads_as_none(self, hass, raw):
        monitor = {**PUSH_MONITOR_UP, "lastHeartbeat": raw}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        heartbeat = next(e for e in entities if "last_heartbeat" in e.unique_id)
        assert heartbeat.native_value is None

    async def test_timestamp_sensor_device_class(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ts = next(e for e in entities if "ssl_valid_until" in e.unique_id)
        assert ts.device_class == SensorDeviceClass.TIMESTAMP


class TestSensorEntityCount:
    async def test_http_monitor_with_ssl_sensor_count(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == HTTP_SSL_SENSOR_COUNT

    async def test_http_monitor_without_ssl_sensor_count(self, hass):
        coordinator = _make_coordinator(hass, [HTTP_MONITOR_NO_SSL])
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == HTTP_NO_SSL_SENSOR_COUNT

    async def test_push_monitor_sensor_count(self, hass):
        coordinator = _make_coordinator(hass, [PUSH_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == PUSH_SENSOR_COUNT

    async def test_sensor_unique_ids_are_unique_across_all_monitors(self, hass):
        coordinator = _make_coordinator(
            hass, [HTTP_MONITOR_UP, HTTP_MONITOR_DOWN, PUSH_MONITOR_UP, ICMP_MONITOR_UP]
        )
        entities = await _setup_integration(hass, coordinator)
        ids = [e.unique_id for e in entities]
        assert len(ids) == len(set(ids))

    async def test_icmp_monitor_with_metrics_sensor_count(self, hass):
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == ICMP_METRICS_SENSOR_COUNT

    async def test_icmp_monitor_without_metrics_sensor_count(self, hass):
        monitor = {**ICMP_MONITOR_UP, "metricsHistoryEnabled": False}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == ICMP_NO_METRICS_SENSOR_COUNT


class TestIcmpSensors:
    async def test_icmp_uptime_percentage(self, hass):
        stats = {"icmp_30": ICMP_MONITOR_STATS}
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        pct = next(e for e in entities if "uptime_ratio" in e.unique_id)
        assert pct.native_value == pytest.approx(99.99, abs=0.001)

    async def test_icmp_avg_latency_sensor(self, hass):
        stats = {"icmp_30": ICMP_MONITOR_STATS}
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        rt = next(e for e in entities if "average_latency_in_ms" in e.unique_id)
        assert rt.native_value == 10

    async def test_icmp_avg_latency_not_created_when_metrics_disabled(self, hass):
        monitor = {**ICMP_MONITOR_UP, "metricsHistoryEnabled": False}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        rt_sensors = [e for e in entities if "average_latency_in_ms" in e.unique_id]
        assert len(rt_sensors) == 0

    async def test_icmp_avg_packet_loss_sensor(self, hass):
        stats = {"icmp_30": ICMP_MONITOR_STATS}
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        pkt = next(e for e in entities if "average_packet_loss" in e.unique_id)
        assert pkt.native_value == 0

    async def test_icmp_avg_packet_loss_not_created_when_metrics_disabled(self, hass):
        monitor = {**ICMP_MONITOR_UP, "metricsHistoryEnabled": False}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        pkt_sensors = [e for e in entities if "average_packet_loss" in e.unique_id]
        assert len(pkt_sensors) == 0

    async def test_icmp_avg_packet_loss_none_when_no_stats(self, hass):
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_UP], stats_map={})
        entities = await _setup_integration(hass, coordinator)

        pkt = next(e for e in entities if "average_packet_loss" in e.unique_id)
        assert pkt.native_value is None

    async def test_icmp_has_no_timestamp_sensors(self, hass):
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ts_entities = [
            e for e in entities if e.device_class == SensorDeviceClass.TIMESTAMP
        ]
        assert len(ts_entities) == 0

    async def test_icmp_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [ICMP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        pct = next(e for e in entities if "uptime_ratio" in e.unique_id)
        assert pct.unique_id == "kuvasz_uptime_test_entry_icmp_30_uptime_ratio"

        pkt = next(e for e in entities if "average_packet_loss" in e.unique_id)
        assert pkt.unique_id == "kuvasz_uptime_test_entry_icmp_30_average_packet_loss"


class TestTcpSensors:
    async def test_tcp_monitor_with_metrics_sensor_count(self, hass):
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == TCP_METRICS_SENSOR_COUNT

    async def test_tcp_monitor_without_metrics_sensor_count(self, hass):
        monitor = {**TCP_MONITOR_UP, "metricsHistoryEnabled": False}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == TCP_NO_METRICS_SENSOR_COUNT

    async def test_tcp_uptime_percentage(self, hass):
        stats = {"tcp_40": TCP_MONITOR_STATS}
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        pct = next(e for e in entities if "uptime_ratio" in e.unique_id)
        assert pct.native_value == pytest.approx(99.95, abs=0.001)

    async def test_tcp_avg_latency_sensor(self, hass):
        stats = {"tcp_40": TCP_MONITOR_STATS}
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        rt = next(e for e in entities if "average_latency_in_ms" in e.unique_id)
        assert rt.native_value == 15

    async def test_tcp_avg_latency_not_created_when_metrics_disabled(self, hass):
        monitor = {**TCP_MONITOR_UP, "metricsHistoryEnabled": False}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        rt_sensors = [e for e in entities if "average_latency_in_ms" in e.unique_id]
        assert len(rt_sensors) == 0

    async def test_tcp_avg_latency_none_when_no_stats(self, hass):
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP], stats_map={})
        entities = await _setup_integration(hass, coordinator)

        rt = next(e for e in entities if "average_latency_in_ms" in e.unique_id)
        assert rt.native_value is None

    async def test_tcp_has_no_packet_loss_sensor(self, hass):
        """Packet loss is ICMP-only; TCP stats carry no packetLossStats."""
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        pkt_sensors = [e for e in entities if "average_packet_loss" in e.unique_id]
        assert len(pkt_sensors) == 0

    async def test_tcp_has_no_timestamp_sensors(self, hass):
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ts_entities = [
            e for e in entities if e.device_class == SensorDeviceClass.TIMESTAMP
        ]
        assert len(ts_entities) == 0

    async def test_tcp_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [TCP_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        pct = next(e for e in entities if "uptime_ratio" in e.unique_id)
        assert pct.unique_id == "kuvasz_uptime_test_entry_tcp_40_uptime_ratio"

        rt = next(e for e in entities if "average_latency_in_ms" in e.unique_id)
        assert rt.unique_id == "kuvasz_uptime_test_entry_tcp_40_average_latency_in_ms"


class TestDnsSensors:
    async def test_dns_monitor_with_metrics_sensor_count(self, hass):
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == DNS_METRICS_SENSOR_COUNT

    async def test_dns_monitor_without_metrics_sensor_count(self, hass):
        monitor = {**DNS_MONITOR_UP, "metricsHistoryEnabled": False}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == DNS_NO_METRICS_SENSOR_COUNT

    async def test_dns_uptime_percentage(self, hass):
        stats = {"dns_50": DNS_MONITOR_STATS}
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        pct = next(e for e in entities if "uptime_ratio" in e.unique_id)
        assert pct.native_value == pytest.approx(99.98, abs=0.001)

    async def test_dns_avg_latency_sensor(self, hass):
        stats = {"dns_50": DNS_MONITOR_STATS}
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        rt = next(e for e in entities if "average_latency_in_ms" in e.unique_id)
        assert rt.native_value == 12

    async def test_dns_avg_latency_not_created_when_metrics_disabled(self, hass):
        monitor = {**DNS_MONITOR_UP, "metricsHistoryEnabled": False}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        rt_sensors = [e for e in entities if "average_latency_in_ms" in e.unique_id]
        assert len(rt_sensors) == 0

    async def test_dns_avg_latency_none_when_no_stats(self, hass):
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP], stats_map={})
        entities = await _setup_integration(hass, coordinator)

        rt = next(e for e in entities if "average_latency_in_ms" in e.unique_id)
        assert rt.native_value is None

    async def test_dns_has_no_packet_loss_sensor(self, hass):
        """Packet loss is ICMP-only; DNS stats carry no packetLossStats."""
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        pkt_sensors = [e for e in entities if "average_packet_loss" in e.unique_id]
        assert len(pkt_sensors) == 0

    async def test_dns_has_no_timestamp_sensors(self, hass):
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ts_entities = [
            e for e in entities if e.device_class == SensorDeviceClass.TIMESTAMP
        ]
        assert len(ts_entities) == 0

    async def test_dns_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [DNS_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        pct = next(e for e in entities if "uptime_ratio" in e.unique_id)
        assert pct.unique_id == "kuvasz_uptime_test_entry_dns_50_uptime_ratio"

        rt = next(e for e in entities if "average_latency_in_ms" in e.unique_id)
        assert rt.unique_id == "kuvasz_uptime_test_entry_dns_50_average_latency_in_ms"


class TestDockerSensors:
    async def test_docker_monitor_with_metrics_sensor_count(self, hass):
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == DOCKER_METRICS_SENSOR_COUNT

    async def test_docker_monitor_without_metrics_sensor_count(self, hass):
        monitor = {**DOCKER_MONITOR_UP, "metricsHistoryEnabled": False}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)
        assert len(entities) == DOCKER_NO_METRICS_SENSOR_COUNT

    async def test_docker_uptime_percentage(self, hass):
        stats = {"docker_60": DOCKER_MONITOR_STATS}
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        pct = next(e for e in entities if "uptime_ratio" in e.unique_id)
        assert pct.native_value == pytest.approx(99.97, abs=0.001)

    async def test_docker_has_no_latency_sensor(self, hass):
        """Docker stats carry no latencyStats, so no latency entity is exposed."""
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        rt_sensors = [e for e in entities if "average_latency_in_ms" in e.unique_id]
        assert len(rt_sensors) == 0

    async def test_docker_has_no_packet_loss_sensor(self, hass):
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        pkt_sensors = [e for e in entities if "average_packet_loss" in e.unique_id]
        assert len(pkt_sensors) == 0

    async def test_docker_avg_cpu_usage_sensor(self, hass):
        stats = {"docker_60": DOCKER_MONITOR_STATS}
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        cpu = next(e for e in entities if "average_cpu_usage" in e.unique_id)
        assert cpu.native_value == 3.5
        assert cpu.native_unit_of_measurement == PERCENTAGE
        assert cpu.state_class == SensorStateClass.MEASUREMENT

    async def test_docker_avg_memory_usage_sensor(self, hass):
        stats = {"docker_60": DOCKER_MONITOR_STATS}
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        mem = next(e for e in entities if "average_memory_usage" in e.unique_id)
        assert mem.native_value == 104857600
        assert mem.device_class == SensorDeviceClass.DATA_SIZE
        assert mem.state_class == SensorStateClass.MEASUREMENT

    async def test_docker_memory_usage_units(self, hass):
        """The API reports bytes; Home Assistant is asked to display MiB."""
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        mem = next(e for e in entities if "average_memory_usage" in e.unique_id)
        assert mem.native_unit_of_measurement == UnitOfInformation.BYTES
        assert mem.suggested_unit_of_measurement == UnitOfInformation.MEBIBYTES

    async def test_docker_usage_sensors_not_created_when_metrics_disabled(self, hass):
        monitor = {**DOCKER_MONITOR_UP, "metricsHistoryEnabled": False}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        usage_sensors = [
            e
            for e in entities
            if "average_cpu_usage" in e.unique_id
            or "average_memory_usage" in e.unique_id
        ]
        assert len(usage_sensors) == 0

    async def test_docker_usage_sensors_none_when_no_stats(self, hass):
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP], stats_map={})
        entities = await _setup_integration(hass, coordinator)

        cpu = next(e for e in entities if "average_cpu_usage" in e.unique_id)
        mem = next(e for e in entities if "average_memory_usage" in e.unique_id)
        assert cpu.native_value is None
        assert mem.native_value is None

    async def test_docker_usage_sensors_none_when_stats_are_null(self, hass):
        """cpuStats and memoryStats are nullable in the API."""
        stats = {
            "docker_60": {**DOCKER_MONITOR_STATS, "cpuStats": None, "memoryStats": None}
        }
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP], stats_map=stats)
        entities = await _setup_integration(hass, coordinator)

        cpu = next(e for e in entities if "average_cpu_usage" in e.unique_id)
        mem = next(e for e in entities if "average_memory_usage" in e.unique_id)
        assert cpu.native_value is None
        assert mem.native_value is None

    async def test_docker_has_no_timestamp_sensors(self, hass):
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        ts_entities = [
            e for e in entities if e.device_class == SensorDeviceClass.TIMESTAMP
        ]
        assert len(ts_entities) == 0

    async def test_docker_unique_id_format(self, hass):
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        cpu = next(e for e in entities if "average_cpu_usage" in e.unique_id)
        assert cpu.unique_id == "kuvasz_uptime_test_entry_docker_60_average_cpu_usage"

        mem = next(e for e in entities if "average_memory_usage" in e.unique_id)
        assert (
            mem.unique_id == "kuvasz_uptime_test_entry_docker_60_average_memory_usage"
        )


class TestDockerRestartCount:
    async def test_restart_count(self, hass):
        coordinator = _make_coordinator(hass, [DOCKER_MONITOR_UP])
        entities = await _setup_integration(hass, coordinator)

        sensor = next(e for e in entities if e.unique_id.endswith("_restart_count"))
        assert sensor.unique_id == "kuvasz_uptime_test_entry_docker_60_restart_count"
        assert sensor.entity_id == "sensor.kuvasz_docker_my_container_restart_count"
        assert sensor.native_value == 2
        assert sensor.state_class == SensorStateClass.TOTAL_INCREASING

    async def test_unknown_before_the_first_inspection(self, hass):
        monitor = {**DOCKER_MONITOR_UP, "restartCount": None}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        sensor = next(e for e in entities if e.unique_id.endswith("_restart_count"))
        assert sensor.native_value is None

    async def test_not_created_for_older_versions(self, hass):
        monitor = {k: v for k, v in DOCKER_MONITOR_UP.items() if k != "restartCount"}
        coordinator = _make_coordinator(hass, [monitor])
        entities = await _setup_integration(hass, coordinator)

        assert not [e for e in entities if "restart_count" in e.unique_id]
