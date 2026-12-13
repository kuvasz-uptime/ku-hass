"""Switch for enabling/disabling Kuvasz monitors (writable monitor types only)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, override

from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import HomeAssistantError

from .api import KuvaszApiError, KuvaszAuthError
from .const import DOMAIN
from .entity import KuvaszMonitorEntity
from .monitor_types import MONITOR_TYPES_BY_KEY

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .coordinator import KuvaszConfigEntry, KuvaszCoordinator

# Each toggle is one API call; send them one at a time.
PARALLEL_UPDATES = 1


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: KuvaszConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Kuvasz switches for a config entry."""
    coordinator = entry.runtime_data
    async_add_entities(
        KuvaszEnabledSwitch(coordinator, monitor)
        for monitor in coordinator.data.monitors
        if not coordinator.data.is_read_only(monitor["_type"])
    )


class KuvaszEnabledSwitch(KuvaszMonitorEntity, SwitchEntity):
    """Switch that enables or disables a writable Kuvasz monitor."""

    _attr_translation_key = "enabled"

    def __init__(self, coordinator: KuvaszCoordinator, monitor: dict[str, Any]) -> None:
        """Initialize the enabled switch."""
        super().__init__(coordinator, monitor)
        self._attr_unique_id = self._build_unique_id("enabled_switch")
        self.entity_id = self._build_entity_id("switch", "enabled")

    @property
    @override
    def is_on(self) -> bool | None:
        """Return True if the monitor is currently enabled."""
        enabled = self._monitor_data.get("enabled")
        if enabled is None:
            return None
        return bool(enabled)

    @override
    async def async_turn_on(self, **_kwargs: Any) -> None:
        """Enable the monitor."""
        await self._set_enabled(enabled=True)

    @override
    async def async_turn_off(self, **_kwargs: Any) -> None:
        """Disable the monitor."""
        await self._set_enabled(enabled=False)

    async def _set_enabled(self, *, enabled: bool) -> None:
        try:
            await self.coordinator.client.patch_monitor(
                MONITOR_TYPES_BY_KEY[self._monitor_type],
                self._monitor_id,
                {"enabled": enabled},
            )
        except KuvaszApiError as err:
            if isinstance(err, KuvaszAuthError):
                # Ask for a new key now instead of waiting for the next poll.
                self.coordinator.config_entry.async_start_reauth(self.coordinator.hass)
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="enable_failed" if enabled else "disable_failed",
                translation_placeholders={
                    "monitor": self._monitor_label,
                    "error": str(err),
                },
            ) from err
        # Show the change right away. The refresh confirms it, but one asked for
        # shortly after the previous one (e.g. when switching back) waits out the
        # coordinator's cooldown, which would show the old state for seconds.
        self.coordinator.data.update_monitor(
            self._monitor_type, self._monitor_id, {"enabled": enabled}
        )
        self.coordinator.async_update_listeners()
        await self.coordinator.async_request_refresh()
