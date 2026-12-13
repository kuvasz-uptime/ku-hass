"""Binary sensors for Kuvasz monitors and the instance's own connectivity."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, override

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.components.binary_sensor.const import BinarySensorDeviceClass
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import (
    CONNECTIVITY_STATE_DOWN,
    CONNECTIVITY_STATE_UP,
    DOMAIN,
    MONITOR_TYPE_DNS,
    MONITOR_TYPE_DOCKER,
    MONITOR_TYPE_HTTP,
    MONITOR_TYPE_ICMP,
    MONITOR_TYPE_PUSH,
    MONITOR_TYPE_TCP,
    SSL_STATUS_INVALID,
    UPTIME_STATUS_UP,
)
from .coordinator import KuvaszCoordinator
from .entity import KuvaszMonitorEntity, server_device_info

if TYPE_CHECKING:
    from datetime import datetime

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.device_registry import DeviceInfo
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import KuvaszConfigEntry

PARALLEL_UPDATES = 0


def _format_record_matchers(matchers: list[dict[str, Any]] | None) -> list[str]:
    """Render DNS record matchers as readable "TYPE MATCH value" strings."""
    return [
        " ".join(
            str(part)
            for part in (m.get("recordType"), m.get("matchType"), m.get("value"))
            if part is not None
        )
        for m in matchers or []
    ]


def _target(data: dict[str, Any], resolved_key: str, raw_key: str) -> Any:
    """
    Return what a monitor checks, with its meta values filled in.

    Since Kuvasz 4.10.0 the target can be a template, e.g.
    `https://{{ metaValues.host }}/health`, and the API sends the rendered
    value too. The raw value is the fallback: older versions don't send the
    rendered one, and it is null when the template can't be rendered, in which
    case the template itself helps to find the problem.
    """
    return data.get(resolved_key) or data.get(raw_key)


def _parse(raw: str | None) -> datetime | None:
    return dt_util.parse_datetime(raw) if raw else None


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: KuvaszConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Kuvasz binary sensors for a config entry."""
    coordinator = entry.runtime_data
    entities: list[BinarySensorEntity] = []

    for monitor in coordinator.data.monitors:
        entities.append(KuvaszUptimeBinarySensor(coordinator, monitor))
        entities.append(KuvaszEnabledBinarySensor(coordinator, monitor))
        if monitor["_type"] == MONITOR_TYPE_HTTP and monitor.get("sslCheckEnabled"):
            entities.append(KuvaszSslBinarySensor(coordinator, monitor))
        # Older Kuvasz versions don't tell whether a monitor is in maintenance.
        if "inMaintenance" in monitor:
            entities.append(KuvaszMaintenanceBinarySensor(coordinator, monitor))

    # Only reported by the Kuvasz versions that check their own connectivity.
    if coordinator.data.connectivity is not None:
        entities.append(KuvaszConnectivityBinarySensor(coordinator))

    async_add_entities(entities)


class KuvaszUptimeBinarySensor(KuvaszMonitorEntity, BinarySensorEntity):
    """Binary sensor representing a monitor's uptime status (UP = on)."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_translation_key = "uptime_status"
    # These move on every check (Kuvasz bumps a push monitor's updated_at with
    # every heartbeat). Leaving them out of the recorder keeps it from storing a
    # new attributes row each time; the state row is still written.
    _unrecorded_attributes = frozenset(
        {
            "last_uptime_check",
            "next_uptime_check",
            "next_expected_heartbeat",
            "updated_at",
        }
    )

    def __init__(self, coordinator: KuvaszCoordinator, monitor: dict[str, Any]) -> None:
        """Initialize the uptime binary sensor."""
        super().__init__(coordinator, monitor)
        self._attr_unique_id = self._build_unique_id("uptime_status")
        self.entity_id = self._build_entity_id("binary_sensor", "uptime_status")

    @property
    @override
    def is_on(self) -> bool | None:
        """Return True if the monitor's uptime status is UP."""
        status: str | None = self._monitor_data.get("uptimeStatus")
        if status is None:
            return None
        return status == UPTIME_STATUS_UP

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return monitor configuration as extra state attributes."""
        data = self._monitor_data
        attrs: dict[str, Any] = {
            "failure_count_threshold": data.get("failureCountThreshold"),
            "uptime_error": data.get("uptimeError"),
            "uptime_status_started_at": data.get("uptimeStatusStartedAt"),
            "last_uptime_check": data.get("lastUptimeCheck"),
            "created_at": data.get("createdAt"),
            "updated_at": data.get("updatedAt"),
            "display_name": data.get("displayName"),
            "category": data.get("category"),
        }
        # Meta values can fill in a secret of a sensitive URL, e.g. its token.
        if not data.get("sensitiveUrl"):
            attrs["meta_values"] = data.get("metaValues")
        if self._monitor_type == MONITOR_TYPE_HTTP:
            if not data.get("sensitiveUrl"):
                attrs["url"] = _target(data, "resolvedUrl", "url")
            attrs.update(
                {
                    "next_uptime_check": data.get("nextUptimeCheck"),
                    "uptime_check_interval": data.get("uptimeCheckInterval"),
                    "request_method": data.get("requestMethod"),
                    "follow_redirects": data.get("followRedirects"),
                    "force_no_cache": data.get("forceNoCache"),
                    "latency_history_enabled": data.get("latencyHistoryEnabled"),
                    "expected_status_codes": data.get("expectedStatusCodes"),
                    "response_time_threshold_millis": data.get(
                        "responseTimeThresholdMillis"
                    ),
                    "expected_keyword": data.get("expectedKeyword"),
                    "expected_keyword_case_sensitive": data.get(
                        "expectedKeywordCaseSensitive"
                    ),
                    "expected_keyword_negated": data.get("expectedKeywordNegated"),
                }
            )
        elif self._monitor_type == MONITOR_TYPE_PUSH:
            attrs.update(
                {
                    "next_expected_heartbeat": data.get("nextExpectedHeartbeat"),
                    "heartbeat_interval": data.get("heartbeatInterval"),
                    "grace_period": data.get("gracePeriod"),
                    "heartbeat_history_enabled": data.get("heartbeatHistoryEnabled"),
                }
            )
        elif self._monitor_type == MONITOR_TYPE_ICMP:
            attrs.update(
                {
                    "host": _target(data, "resolvedHost", "host"),
                    "next_uptime_check": data.get("nextUptimeCheck"),
                    "uptime_check_interval": data.get("uptimeCheckInterval"),
                    "packet_count": data.get("packetCount"),
                    "timeout_seconds": data.get("timeoutSeconds"),
                    "packet_loss_threshold": data.get("packetLossThreshold"),
                    "metrics_history_enabled": data.get("metricsHistoryEnabled"),
                }
            )
        elif self._monitor_type == MONITOR_TYPE_TCP:
            attrs.update(
                {
                    "host": _target(data, "resolvedHost", "host"),
                    "port": data.get("port"),
                    "next_uptime_check": data.get("nextUptimeCheck"),
                    "uptime_check_interval": data.get("uptimeCheckInterval"),
                    "timeout_ms": data.get("timeoutMs"),
                    "latency_threshold_ms": data.get("latencyThresholdMs"),
                    "metrics_history_enabled": data.get("metricsHistoryEnabled"),
                }
            )
        elif self._monitor_type == MONITOR_TYPE_DNS:
            attrs.update(
                {
                    "host": _target(data, "resolvedHost", "host"),
                    "resolver_host": data.get("resolverHost"),
                    "resolver_port": data.get("resolverPort"),
                    "transport": data.get("transport"),
                    "record_matchers": _format_record_matchers(
                        data.get("recordMatchers")
                    ),
                    "expected_response_code": data.get("expectedResponseCode"),
                    "include_all_sections": data.get("includeAllSections"),
                    "drift_detection_enabled": data.get("driftDetectionEnabled"),
                    "drift_record_types": data.get("driftRecordTypes"),
                    "next_uptime_check": data.get("nextUptimeCheck"),
                    "uptime_check_interval": data.get("uptimeCheckInterval"),
                    "timeout_ms": data.get("timeoutMs"),
                    "latency_threshold_ms": data.get("latencyThresholdMs"),
                    "metrics_history_enabled": data.get("metricsHistoryEnabled"),
                }
            )
        elif self._monitor_type == MONITOR_TYPE_DOCKER:
            attrs.update(
                {
                    "docker_host": data.get("dockerHost"),
                    "container": _target(data, "resolvedContainer", "container"),
                    "image": data.get("image"),
                    "container_created_at": data.get("containerCreatedAt"),
                    "restart_alert_enabled": data.get("restartAlertEnabled"),
                    "next_uptime_check": data.get("nextUptimeCheck"),
                    "uptime_check_interval": data.get("uptimeCheckInterval"),
                    "timeout_ms": data.get("timeoutMs"),
                    "metrics_history_enabled": data.get("metricsHistoryEnabled"),
                }
            )
        return attrs


class KuvaszEnabledBinarySensor(KuvaszMonitorEntity, BinarySensorEntity):
    """Binary sensor representing whether a Kuvasz monitor is enabled."""

    _attr_translation_key = "enabled"

    def __init__(self, coordinator: KuvaszCoordinator, monitor: dict[str, Any]) -> None:
        """Initialize the enabled binary sensor."""
        super().__init__(coordinator, monitor)
        self._attr_unique_id = self._build_unique_id("enabled")
        self.entity_id = self._build_entity_id("binary_sensor", "enabled")

    @property
    @override
    def is_on(self) -> bool | None:
        """Return True if the monitor is enabled."""
        enabled = self._monitor_data.get("enabled")
        if enabled is None:
            return None
        return bool(enabled)


class KuvaszSslBinarySensor(KuvaszMonitorEntity, BinarySensorEntity):
    """Binary sensor representing an HTTP monitor's SSL certificate validity."""

    _attr_device_class = BinarySensorDeviceClass.SAFETY
    _attr_translation_key = "ssl_status"
    # These move on every check. Leaving them out of the recorder keeps it from
    # storing a new attributes row each time; the state row is still written.
    _unrecorded_attributes = frozenset({"last_ssl_check", "next_ssl_check"})

    def __init__(self, coordinator: KuvaszCoordinator, monitor: dict[str, Any]) -> None:
        """Initialize the SSL binary sensor."""
        super().__init__(coordinator, monitor)
        self._attr_unique_id = self._build_unique_id("ssl_status")
        self.entity_id = self._build_entity_id("binary_sensor", "ssl_status")

    @property
    @override
    def is_on(self) -> bool | None:
        """Return True if the SSL certificate is invalid (problem detected)."""
        status: str | None = self._monitor_data.get("sslStatus")
        if status is None:
            return None
        return status == SSL_STATUS_INVALID

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return SSL certificate details as extra state attributes."""
        data = self._monitor_data
        return {
            "ssl_status": data.get("sslStatus"),
            "ssl_error": data.get("sslError"),
            "ssl_expiry_threshold": data.get("sslExpiryThreshold"),
            "ssl_status_started_at": data.get("sslStatusStartedAt"),
            "last_ssl_check": data.get("lastSSLCheck"),
            "next_ssl_check": data.get("nextSSLCheck"),
            "ssl_valid_until": data.get("sslValidUntil"),
        }


class KuvaszMaintenanceBinarySensor(KuvaszMonitorEntity, BinarySensorEntity):
    """Binary sensor that is on while a maintenance window covers the monitor."""

    _attr_translation_key = "in_maintenance"

    def __init__(self, coordinator: KuvaszCoordinator, monitor: dict[str, Any]) -> None:
        """Initialize the maintenance binary sensor."""
        super().__init__(coordinator, monitor)
        self._attr_unique_id = self._build_unique_id("in_maintenance")
        self.entity_id = self._build_entity_id("binary_sensor", "in_maintenance")

    @property
    @override
    def is_on(self) -> bool | None:
        """Return True if an active maintenance window covers the monitor."""
        in_maintenance = self._monitor_data.get("inMaintenance")
        if in_maintenance is None:
            return None
        return bool(in_maintenance)

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """
        Return the active windows, when they end and when the next one starts.

        Kuvasz lists the enabled windows that affect the monitor. `ends_at` is
        null while any active window runs without an end (a manual one).
        """
        windows: list[dict[str, Any]] = (
            self._monitor_data.get("maintenanceWindows") or []
        )
        active = [w for w in windows if w.get("active")]
        ends = [_parse(w.get("endsAt")) for w in active]
        known_ends = [end for end in ends if end is not None]
        ends_at = (
            max(known_ends) if known_ends and len(known_ends) == len(ends) else None
        )
        starts = [d for d in (_parse(w.get("nextStart")) for w in windows) if d]
        return {
            "active_windows": [w.get("name") for w in active],
            "ends_at": ends_at.isoformat() if ends_at else None,
            "next_start": min(starts).isoformat() if starts else None,
        }


class KuvaszConnectivityBinarySensor(
    CoordinatorEntity[KuvaszCoordinator], BinarySensorEntity
):
    """
    Binary sensor for the outbound connectivity of the Kuvasz instance itself.

    While it's off, Kuvasz suspends the checks of the monitors that don't ignore
    the connectivity check, instead of marking them DOWN.
    """

    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_translation_key = "outbound_connectivity"
    # Moves on every connectivity check.
    _unrecorded_attributes = frozenset({"last_checked_at"})

    def __init__(self, coordinator: KuvaszCoordinator) -> None:
        """Initialize the connectivity binary sensor."""
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_outbound_connectivity"

    @property
    def _connectivity(self) -> dict[str, Any]:
        return self.coordinator.data.connectivity or {}

    @property
    @override
    def device_info(self) -> DeviceInfo:
        """Return device info for the Kuvasz server hub device."""
        return server_device_info(self.coordinator)

    @property
    @override
    def is_on(self) -> bool | None:
        """Return True if the instance can reach the outside world."""
        state = self._connectivity.get("state")
        if state == CONNECTIVITY_STATE_UP:
            return True
        if state == CONNECTIVITY_STATE_DOWN:
            return False
        return None

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return whether the checks are suspended, and since when it is down."""
        data = self._connectivity
        return {
            "checks_suspended": data.get("checksSuspended"),
            "down_since": data.get("downSince"),
            "last_error": data.get("lastError"),
            "last_checked_at": data.get("lastCheckedAt"),
        }
