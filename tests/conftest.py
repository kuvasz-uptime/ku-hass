"""Shared fixtures for Kuvasz integration tests."""

from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.syrupy import HomeAssistantSnapshotExtension

from custom_components.kuvasz_uptime.const import DOMAIN

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Allow HA to discover integrations under custom_components/."""
    return


@pytest.fixture
def snapshot(snapshot):
    """
    Use the HA snapshot extension.

    The harness overrides syrupy's fixture to do this, but with syrupy 6 the
    plugins register in the other order and syrupy's own fixture wins.
    """
    return snapshot.use_extension(HomeAssistantSnapshotExtension)


# ---------------------------------------------------------------------------
# API response fixtures (match Kuvasz DTO field names exactly)
# ---------------------------------------------------------------------------

# Kuvasz 4.10 monitors (HTTP, TCP, DNS, Docker) carry display names, categories,
# meta values, the rendered target and the maintenance state. Push and ICMP keep
# the shape of older versions, so that every new field is tested as optional.

HTTP_MONITOR_UP = {
    "id": 1,
    "name": "My Website",
    "displayName": None,
    "url": "https://{{ metaValues.host }}",
    "resolvedUrl": "https://example.com",
    "metaValues": {"host": "example.com", "customer": "acme"},
    "category": "Websites",
    "sensitiveUrl": False,
    "uptimeCheckInterval": 60,
    "enabled": True,
    "sslCheckEnabled": True,
    "requestMethod": "GET",
    "latencyHistoryEnabled": True,
    "forceNoCache": False,
    "followRedirects": True,
    "sslExpiryThreshold": 30,
    "failureCountThreshold": 1,
    "integrations": [],
    "expectedStatusCodes": [200],
    "requestHeaders": {},
    "expectedHeaders": {},
    "requestBody": None,
    "createdAt": "2024-01-01T00:00:00Z",
    "updatedAt": None,
    "uptimeStatus": "UP",
    "sslStatus": "VALID",
    "uptimeStatusStartedAt": "2024-01-01T00:00:00Z",
    "lastUptimeCheck": "2024-01-01T01:00:00Z",
    "nextUptimeCheck": "2024-01-01T01:01:00Z",
    "sslStatusStartedAt": "2024-01-01T00:00:00Z",
    "lastSSLCheck": "2024-01-01T01:00:00Z",
    "nextSSLCheck": "2024-01-01T01:01:00Z",
    "uptimeError": None,
    "sslError": None,
    "sslValidUntil": "2025-01-01T00:00:00Z",
    "responseTimeThresholdMillis": None,
    "expectedKeyword": None,
    "expectedKeywordCaseSensitive": False,
    "expectedKeywordNegated": False,
    "effectiveIntegrations": [],
    "statusPages": [],
    "maintenanceWindows": [],
    "inMaintenance": False,
    "_type": "http",
}

HTTP_MONITOR_DOWN = {
    **HTTP_MONITOR_UP,
    "id": 2,
    "name": "Down Service",
    "uptimeStatus": "DOWN",
    "sslStatus": "INVALID",
    "sslCheckEnabled": True,
    "uptimeError": "Reason: Connect Error: Connection refused: example.com/10.0.0.5",
    "sslError": "SSL Handshake failed: PKIX path validation failed",
}

HTTP_MONITOR_NO_SSL = {
    **HTTP_MONITOR_UP,
    "id": 3,
    "name": "No SSL Monitor",
    "sslCheckEnabled": False,
    "sslStatus": None,
}

PUSH_MONITOR_UP = {
    "id": 20,
    "name": "My Cron Job",
    "clientSecret": "0b8c3f7e-2d41-4c9a-9e57-6f1a2b3c4d5e",
    "heartbeatInterval": 300,
    "gracePeriod": 60,
    "enabled": True,
    "failureCountThreshold": 1,
    "createdAt": "2024-01-01T00:00:00Z",
    "updatedAt": None,
    "uptimeStatus": "UP",
    "uptimeStatusStartedAt": "2024-01-01T00:00:00Z",
    "lastUptimeCheck": "2024-01-01T01:00:00Z",
    "lastHeartbeat": "2024-01-01T01:00:00Z",
    "nextExpectedHeartbeat": "2024-01-01T01:05:00Z",
    "uptimeError": None,
    "integrations": [],
    "effectiveIntegrations": [],
    "statusPages": [],
    "_type": "push",
}

HTTP_MONITOR_STATS = {
    "id": 1,
    "latencyHistoryEnabled": True,
    "latencyStats": {
        "averageLatencyInMs": 123,
        "minLatencyInMs": 80,
        "maxLatencyInMs": 200,
        "p90LatencyInMs": 180,
        "p95LatencyInMs": 195,
        "p99LatencyInMs": 199,
    },
    "uptimeHistory": {
        "period": "PT24H",
        "incidents": 0,
        "affectedMonitors": 0,
        "uptimeRatio": 0.9987,
        "totalDowntimeSeconds": 45,
    },
    "latencyLogs": [],
}

HTTP_MONITOR_STATS_NO_LATENCY = {
    "id": 2,
    "latencyHistoryEnabled": False,
    "latencyStats": None,
    "uptimeHistory": {
        "period": "PT24H",
        "incidents": 1,
        "affectedMonitors": 1,
        "uptimeRatio": 0.5,
        "totalDowntimeSeconds": 43200,
    },
    "latencyLogs": [],
}

PUSH_MONITOR_STATS = {
    "id": 20,
    "uptimeHistory": {
        "period": "PT24H",
        "incidents": 0,
        "affectedMonitors": 0,
        "uptimeRatio": None,
        "totalDowntimeSeconds": 0,
    },
}

ICMP_MONITOR_UP = {
    "id": 30,
    "name": "My Server",
    "host": "192.168.1.1",
    "uptimeCheckInterval": 60,
    "packetCount": 3,
    "timeoutSeconds": 5,
    "packetLossThreshold": 100,
    "failureCountThreshold": 1,
    "metricsHistoryEnabled": True,
    "enabled": True,
    "createdAt": "2024-01-01T00:00:00Z",
    "updatedAt": "2024-01-02T00:00:00Z",
    "uptimeStatus": "UP",
    "uptimeStatusStartedAt": "2024-01-01T00:00:00Z",
    "lastUptimeCheck": "2024-01-01T01:00:00Z",
    "nextUptimeCheck": "2024-01-01T01:01:00Z",
    "uptimeError": None,
    "integrations": [],
    "effectiveIntegrations": [],
    "statusPages": [],
    "_type": "icmp",
}

ICMP_MONITOR_DOWN = {
    **ICMP_MONITOR_UP,
    "id": 31,
    "name": "Down Server",
    "uptimeStatus": "DOWN",
}

ICMP_MONITOR_STATS = {
    "id": 30,
    "metricsHistoryEnabled": True,
    "uptimeHistory": {
        "period": "PT24H",
        "incidents": 0,
        "affectedMonitors": 0,
        "uptimeRatio": 0.9999,
        "totalDowntimeSeconds": 5,
    },
    "latencyStats": {
        "averageLatencyInMs": 10,
        "minLatencyInMs": 5,
        "maxLatencyInMs": 20,
        "p90LatencyInMs": 18,
        "p95LatencyInMs": 19,
        "p99LatencyInMs": 20,
    },
    "packetLossStats": {
        "averagePacketLossPercentage": 0,
        "minPacketLossPercentage": 0,
        "maxPacketLossPercentage": 0,
        "p90PacketLossPercentage": 0,
        "p95PacketLossPercentage": 0,
        "p99PacketLossPercentage": 0,
    },
    "metricsLogs": [],
}

TCP_MONITOR_UP = {
    "id": 40,
    "name": "My Database",
    "displayName": None,
    "host": "192.168.1.2",
    "resolvedHost": "192.168.1.2",
    "metaValues": {},
    "category": None,
    "port": 5432,
    "uptimeCheckInterval": 60,
    "timeoutMs": 5000,
    "latencyThresholdMs": 1000,
    "failureCountThreshold": 1,
    "metricsHistoryEnabled": True,
    "enabled": True,
    "createdAt": "2024-01-01T00:00:00Z",
    "updatedAt": "2024-01-02T00:00:00Z",
    "uptimeStatus": "UP",
    "uptimeStatusStartedAt": "2024-01-01T00:00:00Z",
    "lastUptimeCheck": "2024-01-01T01:00:00Z",
    "nextUptimeCheck": "2024-01-01T01:01:00Z",
    "uptimeError": None,
    "integrations": [],
    "effectiveIntegrations": [],
    "statusPages": [],
    "maintenanceWindows": [
        {
            "id": 1,
            "name": "Database upgrade",
            "enabled": True,
            "global": False,
            "active": True,
            "start": "2024-01-01T00:30:00Z",
            "duration": "PT2H",
            "nextStart": None,
            "endsAt": "2024-01-01T02:30:00Z",
        },
        {
            "id": 2,
            "name": "Nightly backup",
            "enabled": True,
            "global": True,
            "active": False,
            "cron": "0 3 * * *",
            "duration": "PT30M",
            "nextStart": "2024-01-02T03:00:00Z",
            "endsAt": None,
        },
    ],
    "inMaintenance": True,
    "_type": "tcp",
}

TCP_MONITOR_DOWN = {
    **TCP_MONITOR_UP,
    "id": 41,
    "name": "Down Database",
    "uptimeStatus": "DOWN",
    "maintenanceWindows": [],
    "inMaintenance": False,
}

TCP_MONITOR_STATS = {
    "id": 40,
    "metricsHistoryEnabled": True,
    "uptimeHistory": {
        "period": "PT24H",
        "incidents": 0,
        "affectedMonitors": 0,
        "uptimeRatio": 0.9995,
        "totalDowntimeSeconds": 10,
    },
    "latencyStats": {
        "averageLatencyInMs": 15,
        "minLatencyInMs": 8,
        "maxLatencyInMs": 30,
        "p90LatencyInMs": 25,
        "p95LatencyInMs": 28,
        "p99LatencyInMs": 30,
    },
    "metricsLogs": [],
}

DNS_MONITOR_UP = {
    "id": 50,
    "name": "My Domain",
    "displayName": None,
    "host": "example.com",
    "resolvedHost": "example.com",
    "metaValues": {},
    "category": None,
    "resolverHost": "1.1.1.1",
    "resolverPort": 53,
    "transport": "UDP",
    "recordMatchers": [
        {"recordType": "A", "matchType": "CONTAINS", "value": "93.184.216.34"},
        {"recordType": "MX", "matchType": "EXACT", "value": "10 mail.example.com"},
    ],
    "expectedResponseCode": "NOERROR",
    "includeAllSections": False,
    "driftDetectionEnabled": True,
    "driftRecordTypes": ["NS", "MX"],
    "uptimeCheckInterval": 60,
    "timeoutMs": 5000,
    "latencyThresholdMs": 1000,
    "failureCountThreshold": 1,
    "metricsHistoryEnabled": True,
    "enabled": True,
    "createdAt": "2024-01-01T00:00:00Z",
    "updatedAt": "2024-01-02T00:00:00Z",
    "uptimeStatus": "UP",
    "uptimeStatusStartedAt": "2024-01-01T00:00:00Z",
    "lastUptimeCheck": "2024-01-01T01:00:00Z",
    "nextUptimeCheck": "2024-01-01T01:01:00Z",
    "uptimeError": None,
    "integrations": [],
    "effectiveIntegrations": [],
    "statusPages": [],
    "maintenanceWindows": [],
    "inMaintenance": False,
    "_type": "dns",
}

# Also covers the nullable fields: no custom resolver, no latency threshold,
# and a monitor that asserts nothing (plain A lookup).
DNS_MONITOR_DOWN = {
    **DNS_MONITOR_UP,
    "id": 51,
    "name": "Down Domain",
    "resolverHost": None,
    "latencyThresholdMs": None,
    "recordMatchers": [],
    "driftDetectionEnabled": False,
    "driftRecordTypes": [],
    "uptimeStatus": "DOWN",
}

DNS_MONITOR_STATS = {
    "id": 50,
    "metricsHistoryEnabled": True,
    "uptimeHistory": {
        "period": "PT24H",
        "incidents": 0,
        "affectedMonitors": 0,
        "uptimeRatio": 0.9998,
        "totalDowntimeSeconds": 5,
    },
    "latencyStats": {
        "averageLatencyInMs": 12,
        "minLatencyInMs": 5,
        "maxLatencyInMs": 40,
        "p90LatencyInMs": 20,
        "p95LatencyInMs": 30,
        "p99LatencyInMs": 40,
    },
    "metricsLogs": [],
}

DOCKER_MONITOR_UP = {
    "id": 60,
    "name": "My Container",
    "displayName": "Postgres",
    "dockerHost": "local",
    "container": "{{ metaValues.app }}",
    "resolvedContainer": "postgres",
    "metaValues": {"app": "postgres"},
    "image": "postgres:17",
    "restartCount": 2,
    "containerCreatedAt": "2024-01-01T00:00:00Z",
    "restartAlertEnabled": True,
    "uptimeCheckInterval": 60,
    "timeoutMs": 5000,
    "failureCountThreshold": 1,
    "metricsHistoryEnabled": True,
    "enabled": True,
    "createdAt": "2024-01-01T00:00:00Z",
    "updatedAt": "2024-01-02T00:00:00Z",
    "uptimeStatus": "UP",
    "uptimeStatusStartedAt": "2024-01-01T00:00:00Z",
    "lastUptimeCheck": "2024-01-01T01:00:00Z",
    "nextUptimeCheck": "2024-01-01T01:01:00Z",
    "uptimeError": None,
    "integrations": [],
    "effectiveIntegrations": [],
    "statusPages": [],
    "maintenanceWindows": [],
    "inMaintenance": False,
    "category": None,
    "ignoreConnectivityCheck": False,
    "_type": "docker",
}

# Also covers the nullable image: the container could not be inspected.
DOCKER_MONITOR_DOWN = {
    **DOCKER_MONITOR_UP,
    "id": 61,
    "name": "Down Container",
    "displayName": None,
    "image": None,
    "restartCount": None,
    "uptimeStatus": "DOWN",
    "uptimeError": "No such container: postgres",
}

DOCKER_MONITOR_STATS = {
    "id": 60,
    "metricsHistoryEnabled": True,
    "uptimeHistory": {
        "period": "PT24H",
        "incidents": 0,
        "affectedMonitors": 0,
        "uptimeRatio": 0.9997,
        "totalDowntimeSeconds": 8,
    },
    "cpuStats": {
        "averageCpuUsagePercentage": 3.5,
        "minCpuUsagePercentage": 0.2,
        "maxCpuUsagePercentage": 12.8,
    },
    "memoryStats": {
        "averageMemoryUsageBytes": 104857600,
        "minMemoryUsageBytes": 52428800,
        "maxMemoryUsageBytes": 209715200,
    },
    "metricsLogs": [],
}

SETTINGS_RESPONSE = {
    "versionInfo": {
        "installedVersion": "2.1.0",
        "latestVersion": "2.2.0",
        "latestVersionDetails": "https://github.com/kuvasz-uptime/kuvasz/releases/tag/v2.2.0",
        "isUpToDate": False,
    },
    "app": {
        "editabilityState": {
            "areHttpMonitorsReadOnly": False,
            "areStatusPagesReadOnly": False,
            "arePushMonitorsReadOnly": False,
            "areIcmpMonitorsReadOnly": False,
            "areTcpMonitorsReadOnly": False,
            "areDnsMonitorsReadOnly": False,
            "areDockerMonitorsReadOnly": False,
        },
        "updateChecksEnabled": True,
    },
    "connectivityCheck": {
        "targets": ["1.1.1.1:53", "8.8.8.8:53"],
        "intervalSeconds": 60,
        "timeoutSeconds": 5,
        "state": "UP",
        "checksSuspended": False,
        "lastCheckedAt": "2024-01-01T01:00:00Z",
        "downSince": None,
        "lastError": None,
    },
}

SETTINGS_RESPONSE_READ_ONLY = {
    **SETTINGS_RESPONSE,
    "app": {
        "editabilityState": {
            "areHttpMonitorsReadOnly": True,
            "areStatusPagesReadOnly": True,
            "arePushMonitorsReadOnly": True,
            "areIcmpMonitorsReadOnly": True,
            "areTcpMonitorsReadOnly": True,
            "areDnsMonitorsReadOnly": True,
            "areDockerMonitorsReadOnly": True,
        }
    },
}

# An instance predating ICMP, TCP, DNS and Docker monitors.
SETTINGS_RESPONSE_NO_ICMP = {
    "app": {
        "editabilityState": {
            "areHttpMonitorsReadOnly": False,
            "areStatusPagesReadOnly": False,
            "arePushMonitorsReadOnly": False,
        }
    },
}

# An instance that knows about ICMP monitors, but predates TCP, DNS and Docker ones.
SETTINGS_RESPONSE_NO_TCP = {
    "app": {
        "editabilityState": {
            "areHttpMonitorsReadOnly": False,
            "areStatusPagesReadOnly": False,
            "arePushMonitorsReadOnly": False,
            "areIcmpMonitorsReadOnly": False,
        }
    },
}

# An instance that knows about ICMP and TCP monitors, but predates DNS and Docker
# ones.
SETTINGS_RESPONSE_NO_DNS = {
    "app": {
        "editabilityState": {
            "areHttpMonitorsReadOnly": False,
            "areStatusPagesReadOnly": False,
            "arePushMonitorsReadOnly": False,
            "areIcmpMonitorsReadOnly": False,
            "areTcpMonitorsReadOnly": False,
        }
    },
}

# An instance that knows about ICMP, TCP and DNS monitors, but predates Docker ones.
SETTINGS_RESPONSE_NO_DOCKER = {
    "app": {
        "editabilityState": {
            "areHttpMonitorsReadOnly": False,
            "areStatusPagesReadOnly": False,
            "arePushMonitorsReadOnly": False,
            "areIcmpMonitorsReadOnly": False,
            "areTcpMonitorsReadOnly": False,
            "areDnsMonitorsReadOnly": False,
        }
    },
}


def make_config_entry(hass, entry_id="test_entry"):
    """Return a config entry for building a coordinator directly in tests."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        entry_id=entry_id,
        title="Test Instance",
        data={"name": "Test Instance", "host": "http://kuvasz.local:8080"},
    )
    entry.add_to_hass(hass)
    return entry


# ---------------------------------------------------------------------------
# Full integration setup
# ---------------------------------------------------------------------------

MONITORS = [
    HTTP_MONITOR_UP,
    HTTP_MONITOR_DOWN,
    PUSH_MONITOR_UP,
    ICMP_MONITOR_UP,
    TCP_MONITOR_UP,
    DNS_MONITOR_UP,
    DOCKER_MONITOR_UP,
]

STATS = {
    ("http", 1): HTTP_MONITOR_STATS,
    ("http", 2): HTTP_MONITOR_STATS_NO_LATENCY,
    ("push", 20): PUSH_MONITOR_STATS,
    ("icmp", 30): ICMP_MONITOR_STATS,
    ("tcp", 40): TCP_MONITOR_STATS,
    ("dns", 50): DNS_MONITOR_STATS,
    ("docker", 60): DOCKER_MONITOR_STATS,
}


async def setup_full_integration(hass, platforms, settings=SETTINGS_RESPONSE):
    """Set up a config entry with every monitor type, loading only `platforms`."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        entry_id="test_entry",
        title="Test Instance",
        unique_id="http://kuvasz.local:8080",
        data={
            "name": "Test Instance",
            "host": "http://kuvasz.local:8080",
            "api_key": "test-key",
            "scan_interval": 30,
            "stats_period": "P1D",
            "selected_monitors": [f"{m['_type']}_{m['id']}" for m in MONITORS],
        },
    )
    entry.add_to_hass(hass)

    async def _stats(spec, monitor_id, period):
        return STATS[(spec.key, monitor_id)]

    with (
        patch("custom_components.kuvasz_uptime.PLATFORMS", platforms),
        patch("custom_components.kuvasz_uptime.KuvaszClient") as mock_client,
    ):
        instance = mock_client.return_value
        instance.get_settings = AsyncMock(return_value=settings)
        instance.get_all_monitors = AsyncMock(return_value=[dict(m) for m in MONITORS])
        instance.get_monitor_stats = AsyncMock(side_effect=_stats)

        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    return entry
