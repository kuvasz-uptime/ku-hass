"""Constants for the Kuvasz Uptime integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.helpers.selector import SelectOptionDict

DOMAIN = "kuvasz_uptime"

CONF_API_KEY = "api_key"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_SELECTED_MONITORS = "selected_monitors"
CONF_STATS_PERIOD = "stats_period"
CONF_VERIFY_SSL = "verify_ssl"

DEFAULT_VERIFY_SSL = True

DEFAULT_SCAN_INTERVAL = 30  # seconds
MIN_SCAN_INTERVAL = 10
MAX_SCAN_INTERVAL = 3600

DEFAULT_STATS_PERIOD = "P1D"
STATS_PERIOD_OPTIONS: list[SelectOptionDict] = [
    {"value": "PT1H", "label": "1 hour"},
    {"value": "PT6H", "label": "6 hours"},
    {"value": "PT12H", "label": "12 hours"},
    {"value": "P1D", "label": "1 day"},
    {"value": "P7D", "label": "7 days"},
    {"value": "P30D", "label": "30 days"},
]

API_BASE = "/api/v2"
API_HTTP_MONITORS = f"{API_BASE}/http-monitors"
API_PUSH_MONITORS = f"{API_BASE}/push-monitors"
API_ICMP_MONITORS = f"{API_BASE}/icmp-monitors"
API_TCP_MONITORS = f"{API_BASE}/tcp-monitors"
API_DNS_MONITORS = f"{API_BASE}/dns-monitors"
API_DOCKER_MONITORS = f"{API_BASE}/docker-monitors"

# Paged lists, available since Kuvasz 4.6.0. The v2 lists above are deprecated,
# but they stay the fallback for older instances.
API_V3_BASE = "/api/v3"
API_V3_HTTP_MONITORS = f"{API_V3_BASE}/http-monitors"
API_V3_PUSH_MONITORS = f"{API_V3_BASE}/push-monitors"
API_V3_ICMP_MONITORS = f"{API_V3_BASE}/icmp-monitors"
API_V3_TCP_MONITORS = f"{API_V3_BASE}/tcp-monitors"
API_V3_DNS_MONITORS = f"{API_V3_BASE}/dns-monitors"
API_V3_DOCKER_MONITORS = f"{API_V3_BASE}/docker-monitors"

MONITOR_TYPE_HTTP = "http"
MONITOR_TYPE_PUSH = "push"
MONITOR_TYPE_ICMP = "icmp"
MONITOR_TYPE_TCP = "tcp"
MONITOR_TYPE_DNS = "dns"
MONITOR_TYPE_DOCKER = "docker"

UPTIME_STATUS_UP = "UP"

CONNECTIVITY_STATE_UP = "UP"
CONNECTIVITY_STATE_DOWN = "DOWN"

SSL_STATUS_INVALID = "INVALID"
