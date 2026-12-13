"""DataUpdateCoordinator for Kuvasz."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import TYPE_CHECKING, Any, override

from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import KuvaszApiError, KuvaszAuthError, KuvaszClient
from .const import DEFAULT_STATS_PERIOD, DOMAIN
from .monitor_types import (
    MONITOR_TYPES_BY_KEY,
    monitor_key,
    read_only_monitor_types,
    supported_monitor_types,
)

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

type KuvaszConfigEntry = ConfigEntry[KuvaszCoordinator]


def entry_value(entry: ConfigEntry, key: str, default: Any | None = None) -> Any:
    """Read a value from entry.options first, then entry.data, then default."""
    return entry.options.get(key, entry.data.get(key, default))


# Stats are fetched per monitor, so cap how many requests hit the instance at once.
_MAX_PARALLEL_STATS_REQUESTS = 4


class KuvaszCoordinatorData:
    """Holds all fetched Kuvasz data."""

    def __init__(  # noqa: PLR0913
        self,
        monitors: list[dict[str, Any]],
        stats: dict[str, dict[str, Any]],
        *,
        read_only_types: frozenset[str] = frozenset(),
        version_info: dict[str, Any] | None = None,
        update_checks_enabled: bool = False,
        connectivity: dict[str, Any] | None = None,
    ) -> None:
        """Initialize coordinator data with monitors, stats and read-only types."""
        self.monitors = monitors
        self._monitors_by_key = {(m["_type"], m["id"]): m for m in monitors}
        # stats keyed by "{type}_{id}"
        self.stats = stats
        self.read_only_types = read_only_types
        self.version_info: dict[str, Any] = version_info or {}
        self.update_checks_enabled = update_checks_enabled
        # The instance's own outbound connectivity check. None on versions that
        # don't report it.
        self.connectivity = connectivity

    def monitor(self, monitor_type: str, monitor_id: int) -> dict[str, Any]:
        """Return the given monitor's data, or empty dict if it no longer exists."""
        return self._monitors_by_key.get((monitor_type, monitor_id), {})

    def update_monitor(
        self, monitor_type: str, monitor_id: int, changes: dict[str, Any]
    ) -> None:
        """
        Apply a change Kuvasz has accepted, until the next refresh confirms it.

        The monitor is replaced with an updated copy, so that the data fetched
        earlier is never changed under whoever else holds it.
        """
        key = (monitor_type, monitor_id)
        current = self._monitors_by_key.get(key)
        if current is None:
            return
        updated = {**current, **changes}
        self._monitors_by_key[key] = updated
        self.monitors = [updated if m is current else m for m in self.monitors]

    def monitor_stats(self, monitor_type: str, monitor_id: int) -> dict[str, Any]:
        """Return stats dict for the given monitor, or empty dict if unavailable."""
        return self.stats.get(monitor_key(monitor_type, monitor_id), {})

    def is_read_only(self, monitor_type: str) -> bool:
        """Return True if monitors of the given type cannot be modified via the API."""
        if monitor_type not in MONITOR_TYPES_BY_KEY:
            return True
        return monitor_type in self.read_only_types


class KuvaszCoordinator(DataUpdateCoordinator[KuvaszCoordinatorData]):
    """Coordinator that fetches and caches all Kuvasz monitor data."""

    config_entry: KuvaszConfigEntry

    def __init__(  # noqa: PLR0913
        self,
        hass: HomeAssistant,
        config_entry: KuvaszConfigEntry,
        client: KuvaszClient,
        *,
        scan_interval: int,
        selected_monitors: list[str] | None = None,
        stats_period: str = DEFAULT_STATS_PERIOD,
    ) -> None:
        """Initialize the coordinator with a Kuvasz API client and poll settings."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client
        self._selected_monitors: set[str] | None = (
            set(selected_monitors) if selected_monitors is not None else None
        )
        self._stats_period = stats_period
        # Registry id of the server device, set during setup before the platforms
        # load; monitor devices link to it.
        self.server_device_id: str | None = None

    @override
    async def _async_update_data(self) -> KuvaszCoordinatorData:
        try:
            settings = await self.client.get_settings()
            app_settings = settings.get("app", {})
            monitors = await self.client.get_all_monitors(
                supported_monitor_types(settings)
            )
            if self._selected_monitors is not None:
                monitors = [
                    m
                    for m in monitors
                    if monitor_key(m["_type"], m["id"]) in self._selected_monitors
                ]
            stats = await self._fetch_stats(monitors)
        except KuvaszAuthError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="auth_failed"
            ) from err
        except KuvaszApiError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            ) from err

        return KuvaszCoordinatorData(
            monitors=monitors,
            stats=stats,
            read_only_types=read_only_monitor_types(settings),
            version_info=settings.get("versionInfo"),
            update_checks_enabled=app_settings.get("updateChecksEnabled", False),
            connectivity=settings.get("connectivityCheck"),
        )

    async def _fetch_stats(
        self, monitors: list[dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        semaphore = asyncio.Semaphore(_MAX_PARALLEL_STATS_REQUESTS)

        async def _get_stats(monitor: dict[str, Any]) -> tuple[str, dict[str, Any]]:
            monitor_type = monitor["_type"]
            monitor_id = monitor["id"]
            key = monitor_key(monitor_type, monitor_id)
            spec = MONITOR_TYPES_BY_KEY.get(monitor_type)
            if spec is None:
                return key, {}
            try:
                async with semaphore:
                    data = await self.client.get_monitor_stats(
                        spec, monitor_id, self._stats_period
                    )
            except KuvaszAuthError:
                raise
            except KuvaszApiError:
                _LOGGER.debug("Could not fetch stats for monitor %s", key)
                data = {}
            return key, data

        results = await asyncio.gather(*[_get_stats(m) for m in monitors])
        return dict(results)
