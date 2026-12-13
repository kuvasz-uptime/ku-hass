"""Tests for the Kuvasz config flow."""

from contextlib import contextmanager
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.const import CONF_NAME
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.selector import TextSelectorType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.kuvasz_uptime.api import KuvaszApiError, KuvaszAuthError
from custom_components.kuvasz_uptime.const import (
    CONF_SCAN_INTERVAL,
    CONF_SELECTED_MONITORS,
    CONF_STATS_PERIOD,
    CONF_VERIFY_SSL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)
from tests.conftest import HTTP_MONITOR_UP, PUSH_MONITOR_UP, SETTINGS_RESPONSE

CREDENTIALS = {
    "name": "My Kuvasz",
    "host": "http://kuvasz.local:8080",
    "api_key": "supersecretapikey1234",
    "scan_interval": 60,
    "stats_period": "P7D",
}

ALL_MONITORS = [HTTP_MONITOR_UP, PUSH_MONITOR_UP]
ALL_MONITOR_KEYS = ["http_1", "push_20"]


async def _start_flow(hass):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


async def _complete_flow(hass, credentials=None, selected=None, monitors=None):
    """Run both steps of the config flow and return the final result."""
    credentials = credentials or CREDENTIALS
    monitors = monitors if monitors is not None else ALL_MONITORS
    selected = (
        selected
        if selected is not None
        else [f"{m['_type']}_{m['id']}" for m in monitors]
    )

    with patch(
        "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
    ) as MockClient:
        instance = MockClient.return_value
        instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
        instance.get_all_monitors = AsyncMock(return_value=monitors)

        result = await _start_flow(hass)
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], credentials
        )
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "monitors"

        return await hass.config_entries.flow.async_configure(
            result["flow_id"], {"selected_monitors": selected}
        )


class TestConfigFlowStep1:
    async def test_shows_form_on_init(self, hass):
        result = await _start_flow(hass)
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "user"

    async def test_valid_credentials_advance_to_monitor_step(self, hass):
        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)

            result = await _start_flow(hass)
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], CREDENTIALS
            )

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "monitors"

    async def test_shows_invalid_auth_error(self, hass):
        from custom_components.kuvasz_uptime.api import KuvaszAuthError

        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(side_effect=KuvaszAuthError("bad key"))
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)

            result = await _start_flow(hass)
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], CREDENTIALS
            )

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "user"
        assert result["errors"]["base"] == "invalid_auth"

    async def test_shows_cannot_connect_error(self, hass):
        from custom_components.kuvasz_uptime.api import KuvaszApiError

        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(side_effect=KuvaszApiError("timeout"))
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)

            result = await _start_flow(hass)
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], CREDENTIALS
            )

        assert result["type"] == FlowResultType.FORM
        assert result["errors"]["base"] == "cannot_connect"

    async def test_shows_unknown_error(self, hass):
        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(side_effect=Exception("unexpected"))
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)

            result = await _start_flow(hass)
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], CREDENTIALS
            )

        assert result["type"] == FlowResultType.FORM
        assert result["errors"]["base"] == "unknown"

    async def test_can_retry_after_error(self, hass):
        from custom_components.kuvasz_uptime.api import KuvaszApiError

        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(side_effect=KuvaszApiError("down"))
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)

            result = await _start_flow(hass)
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], CREDENTIALS
            )
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "user"

        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)

            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], CREDENTIALS
            )
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "monitors"


class TestConfigFlowStep2:
    async def test_all_monitors_selected_by_default(self, hass):
        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)

            result = await _start_flow(hass)
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], CREDENTIALS
            )

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "monitors"
        schema_keys = list(result["data_schema"].schema.keys())
        assert any("selected_monitors" in str(k) for k in schema_keys)

    async def test_creates_entry_with_all_monitors_selected(self, hass):
        result = await _complete_flow(hass, selected=ALL_MONITOR_KEYS)

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["data"]["name"] == CREDENTIALS["name"]
        assert result["data"]["host"] == CREDENTIALS["host"]
        assert result["data"]["api_key"] == CREDENTIALS["api_key"]
        assert result["data"]["scan_interval"] == 60
        assert result["data"]["stats_period"] == "P7D"
        assert set(result["data"]["selected_monitors"]) == {"http_1", "push_20"}

    async def test_creates_entry_without_api_key(self, hass):
        credentials_no_key = {k: v for k, v in CREDENTIALS.items() if k != "api_key"}
        result = await _complete_flow(
            hass, credentials=credentials_no_key, selected=ALL_MONITOR_KEYS
        )

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["data"].get("api_key") is None

    async def test_creates_entry_with_subset_of_monitors(self, hass):
        result = await _complete_flow(hass, selected=["http_1"])

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["data"]["selected_monitors"] == ["http_1"]

    async def test_creates_entry_with_no_monitors_selected(self, hass):
        result = await _complete_flow(hass, selected=[])

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["data"]["selected_monitors"] == []

    async def test_entry_title_is_name(self, hass):
        result = await _complete_flow(hass)
        assert result["title"] == CREDENTIALS["name"]

    async def test_aborts_if_same_host_reconfigured_with_different_name(self, hass):
        await _complete_flow(hass)

        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)

            result = await _start_flow(hass)
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {**CREDENTIALS, "name": "Different Name"},
            )

        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "already_configured"

    async def test_rejects_duplicate_name(self, hass):
        await _complete_flow(hass)

        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)

            result = await _start_flow(hass)
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {**CREDENTIALS, "host": "http://other.local:8080"},
            )

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "user"
        assert result["errors"][CONF_NAME] == "name_already_used"

    async def test_rejects_same_name_on_different_host(self, hass):
        await _complete_flow(hass)

        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)

            result = await _start_flow(hass)
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {**CREDENTIALS, "host": "http://other.local:8080"},
            )

        assert result["type"] == FlowResultType.FORM
        assert result["errors"][CONF_NAME] == "name_already_used"

    async def test_name_stored_in_entry_data(self, hass):
        result = await _complete_flow(hass)
        assert result["data"][CONF_NAME] == CREDENTIALS["name"]

    async def test_monitor_options_include_type_label(self, hass):
        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)

            result = await _start_flow(hass)
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], CREDENTIALS
            )

        selector_config = next(iter(result["data_schema"].schema.values())).config
        option_labels = [o["label"] for o in selector_config["options"]]
        assert any("HTTP" in label for label in option_labels)
        assert any("PUSH" in label for label in option_labels)

    async def test_monitor_options_show_display_names(self, hass):
        monitors = [{**HTTP_MONITOR_UP, "displayName": "Shop"}, PUSH_MONITOR_UP]
        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=monitors)

            result = await _start_flow(hass)
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], CREDENTIALS
            )

        selector_config = next(iter(result["data_schema"].schema.values())).config
        assert [o["label"] for o in selector_config["options"]] == [
            # Display names needn't be unique, so the name is shown too.
            "Shop (My Website, HTTP)",
            "My Cron Job (PUSH)",
        ]

    async def test_empty_monitor_list_shows_form(self, hass):
        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=[])

            result = await _start_flow(hass)
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], CREDENTIALS
            )

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "monitors"


class TestConfigFlowScanInterval:
    async def test_default_scan_interval_stored(self, hass):
        result = await _complete_flow(
            hass, credentials={**CREDENTIALS, "scan_interval": DEFAULT_SCAN_INTERVAL}
        )
        assert result["data"]["scan_interval"] == DEFAULT_SCAN_INTERVAL

    async def test_custom_scan_interval_stored(self, hass):
        result = await _complete_flow(
            hass, credentials={**CREDENTIALS, "scan_interval": 120}
        )
        assert result["data"]["scan_interval"] == 120

    async def test_scan_interval_below_minimum_rejected(self, hass):
        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)

            result = await _start_flow(hass)
            with pytest.raises(Exception):  # noqa: B017
                await hass.config_entries.flow.async_configure(
                    result["flow_id"], {**CREDENTIALS, "scan_interval": 5}
                )


class TestConfigFlowVerifySSL:
    async def test_verify_ssl_defaults_to_true(self, hass):
        result = await _complete_flow(hass)
        assert result["data"][CONF_VERIFY_SSL] is True

    async def test_verify_ssl_false_stored(self, hass):
        result = await _complete_flow(
            hass, credentials={**CREDENTIALS, "verify_ssl": False}
        )
        assert result["data"][CONF_VERIFY_SSL] is False

    async def test_verify_ssl_passed_to_client_session(self, hass):
        with (
            patch(
                "custom_components.kuvasz_uptime.config_flow.async_get_clientsession"
            ) as mock_session,
            patch(
                "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
            ) as MockClient,
        ):
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)

            result = await _start_flow(hass)
            await hass.config_entries.flow.async_configure(
                result["flow_id"], {**CREDENTIALS, "verify_ssl": False}
            )

        mock_session.assert_called_once_with(hass, verify_ssl=False)


class TestOptionsFlow:
    async def _setup_entry(self, hass, selected=None):
        """Create a config entry and return it."""
        selected = selected if selected is not None else ALL_MONITOR_KEYS
        result = await _complete_flow(hass, selected=selected)
        assert result["type"] == FlowResultType.CREATE_ENTRY
        return hass.config_entries.async_entries(DOMAIN)[0]

    async def _start_options_flow(self, hass, entry, monitors=None):
        monitors = monitors if monitors is not None else ALL_MONITORS
        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=monitors)
            return await hass.config_entries.options.async_init(entry.entry_id)

    async def test_options_flow_shows_init_form(self, hass):
        entry = await self._setup_entry(hass)
        result = await self._start_options_flow(hass, entry)

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "init"

    async def test_options_flow_prefills_current_scan_interval(self, hass):
        entry = await self._setup_entry(hass)
        result = await self._start_options_flow(hass, entry)

        schema_dict = result["data_schema"].schema
        scan_key = next(k for k in schema_dict if str(k) == CONF_SCAN_INTERVAL)
        assert scan_key.default() == CREDENTIALS["scan_interval"]

    async def test_options_flow_prefills_current_selected_monitors(self, hass):
        entry = await self._setup_entry(hass, selected=["http_1"])
        result = await self._start_options_flow(hass, entry)

        schema_dict = result["data_schema"].schema
        sel_key = next(k for k in schema_dict if str(k) == CONF_SELECTED_MONITORS)
        assert sel_key.default() == ["http_1"]

    async def test_options_flow_drops_deleted_monitors_from_selection(self, hass):
        entry = await self._setup_entry(hass, selected=["http_1", "push_20"])
        remaining = [HTTP_MONITOR_UP]

        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=remaining)
            result = await hass.config_entries.options.async_init(entry.entry_id)

            schema_dict = result["data_schema"].schema
            sel_key = next(k for k in schema_dict if str(k) == CONF_SELECTED_MONITORS)
            assert sel_key.default() == ["http_1"]

            result = await hass.config_entries.options.async_configure(
                result["flow_id"],
                {
                    CONF_SCAN_INTERVAL: CREDENTIALS["scan_interval"],
                    CONF_STATS_PERIOD: CREDENTIALS["stats_period"],
                    CONF_SELECTED_MONITORS: sel_key.default(),
                },
            )

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert entry.options[CONF_SELECTED_MONITORS] == ["http_1"]

    async def test_options_flow_saves_to_entry_options(self, hass):
        entry = await self._setup_entry(hass)

        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)
            result = await hass.config_entries.options.async_init(entry.entry_id)
            result = await hass.config_entries.options.async_configure(
                result["flow_id"],
                {
                    CONF_SCAN_INTERVAL: 120,
                    CONF_STATS_PERIOD: "P7D",
                    CONF_SELECTED_MONITORS: ["http_1"],
                },
            )

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert entry.options[CONF_SCAN_INTERVAL] == 120
        assert entry.options[CONF_STATS_PERIOD] == "P7D"
        assert entry.options[CONF_SELECTED_MONITORS] == ["http_1"]

    async def test_options_flow_aborts_on_api_error(self, hass):
        from custom_components.kuvasz_uptime.api import KuvaszApiError

        entry = await self._setup_entry(hass)

        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(side_effect=KuvaszApiError("down"))
            result = await hass.config_entries.options.async_init(entry.entry_id)

        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "cannot_connect"

    @pytest.mark.parametrize(
        ("error", "reason"),
        [
            (KuvaszAuthError("Invalid API key"), "invalid_auth"),
            (RuntimeError("boom"), "unknown"),
        ],
    )
    async def test_options_flow_aborts_with_specific_reason(self, hass, error, reason):
        entry = await self._setup_entry(hass)

        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            MockClient.return_value.get_settings = AsyncMock(side_effect=error)
            result = await hass.config_entries.options.async_init(entry.entry_id)

        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == reason

    async def test_options_flow_shows_all_current_monitors_as_options(self, hass):
        entry = await self._setup_entry(hass)
        result = await self._start_options_flow(hass, entry)

        schema_dict = result["data_schema"].schema
        sel_key = next(k for k in schema_dict if str(k) == CONF_SELECTED_MONITORS)
        selector_options = schema_dict[sel_key].config["options"]
        option_values = [o["value"] for o in selector_options]
        assert "http_1" in option_values
        assert "push_20" in option_values

    async def test_options_flow_prefills_current_stats_period(self, hass):
        entry = await self._setup_entry(hass)
        result = await self._start_options_flow(hass, entry)

        schema_dict = result["data_schema"].schema
        period_key = next(k for k in schema_dict if str(k) == CONF_STATS_PERIOD)
        assert period_key.default() == CREDENTIALS["stats_period"]

    async def test_options_flow_can_change_stats_period(self, hass):
        entry = await self._setup_entry(hass)

        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)
            result = await hass.config_entries.options.async_init(entry.entry_id)
            result = await hass.config_entries.options.async_configure(
                result["flow_id"],
                {
                    CONF_SCAN_INTERVAL: CREDENTIALS["scan_interval"],
                    CONF_STATS_PERIOD: "P30D",
                    CONF_SELECTED_MONITORS: ALL_MONITOR_KEYS,
                },
            )

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert entry.options[CONF_STATS_PERIOD] == "P30D"

    async def test_options_flow_can_change_selected_monitors(self, hass):
        entry = await self._setup_entry(hass, selected=ALL_MONITOR_KEYS)

        with patch(
            "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
        ) as MockClient:
            instance = MockClient.return_value
            instance.get_settings = AsyncMock(return_value=SETTINGS_RESPONSE)
            instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)
            result = await hass.config_entries.options.async_init(entry.entry_id)
            result = await hass.config_entries.options.async_configure(
                result["flow_id"],
                {
                    CONF_SCAN_INTERVAL: CREDENTIALS["scan_interval"],
                    CONF_STATS_PERIOD: CREDENTIALS["stats_period"],
                    CONF_SELECTED_MONITORS: ["push_20"],
                },
            )

        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert entry.options[CONF_SELECTED_MONITORS] == ["push_20"]


def _make_existing_entry(hass, **data):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="My Kuvasz",
        unique_id="http://kuvasz.local:8080",
        data={
            "name": "My Kuvasz",
            "host": "http://kuvasz.local:8080",
            "api_key": "old-api-key",
            "verify_ssl": True,
            "scan_interval": 30,
            "stats_period": "P1D",
            "selected_monitors": ALL_MONITOR_KEYS,
            **data,
        },
    )
    entry.add_to_hass(hass)
    return entry


@contextmanager
def _patched_client(settings_error=None):
    """Patch the config flow's client and yield the mock class."""
    with patch(
        "custom_components.kuvasz_uptime.config_flow.KuvaszClient"
    ) as mock_client:
        instance = mock_client.return_value
        instance.get_settings = AsyncMock(
            return_value=SETTINGS_RESPONSE, side_effect=settings_error
        )
        instance.get_all_monitors = AsyncMock(return_value=ALL_MONITORS)
        yield mock_client


@pytest.fixture
def mock_setup_entry():
    with patch(
        "custom_components.kuvasz_uptime.async_setup_entry", return_value=True
    ) as mock_setup:
        yield mock_setup


class TestReauthFlow:
    async def test_shows_form(self, hass):
        entry = _make_existing_entry(hass)
        result = await entry.start_reauth_flow(hass)

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "reauth_confirm"
        assert result["description_placeholders"] == {"name": "My Kuvasz"}

    async def test_updates_api_key_and_reloads(self, hass, mock_setup_entry):
        entry = _make_existing_entry(hass)
        result = await entry.start_reauth_flow(hass)

        with _patched_client() as mock_client:
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {"api_key": "new-api-key"}
            )
            await hass.async_block_till_done()

        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "reauth_successful"
        assert entry.data["api_key"] == "new-api-key"
        assert entry.data["host"] == "http://kuvasz.local:8080"
        assert mock_client.call_args.kwargs["api_key"] == "new-api-key"
        mock_setup_entry.assert_called_once()

    async def test_invalid_key_shows_error(self, hass):
        from custom_components.kuvasz_uptime.api import KuvaszAuthError

        entry = _make_existing_entry(hass)
        result = await entry.start_reauth_flow(hass)

        with _patched_client(settings_error=KuvaszAuthError("bad key")):
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {"api_key": "still-wrong"}
            )

        assert result["type"] == FlowResultType.FORM
        assert result["errors"] == {"base": "invalid_auth"}
        assert entry.data["api_key"] == "old-api-key"

    async def test_uses_stored_verify_ssl(self, hass, mock_setup_entry):
        entry = _make_existing_entry(hass, verify_ssl=False)
        result = await entry.start_reauth_flow(hass)

        with (
            _patched_client(),
            patch(
                "custom_components.kuvasz_uptime.config_flow.async_get_clientsession"
            ) as mock_session,
        ):
            await hass.config_entries.flow.async_configure(
                result["flow_id"], {"api_key": "new-api-key"}
            )
            await hass.async_block_till_done()

        mock_session.assert_called_once_with(hass, verify_ssl=False)


class TestReconfigureFlow:
    async def test_shows_form_prefilled(self, hass):
        entry = _make_existing_entry(hass)
        result = await entry.start_reconfigure_flow(hass)

        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "reconfigure"
        host_key = next(k for k in result["data_schema"].schema if str(k) == "host")
        assert host_key.description == {"suggested_value": "http://kuvasz.local:8080"}

    async def test_prefilled_api_key_is_masked(self, hass):
        entry = _make_existing_entry(hass)
        result = await entry.start_reconfigure_flow(hass)

        schema = result["data_schema"].schema
        key = next(k for k in schema if str(k) == "api_key")
        assert schema[key].config["type"] == TextSelectorType.PASSWORD

    async def test_updates_connection_details(self, hass, mock_setup_entry):
        entry = _make_existing_entry(hass)
        result = await entry.start_reconfigure_flow(hass)

        with _patched_client():
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {
                    "host": "https://kuvasz.example.com/",
                    "api_key": "new-api-key",
                    "verify_ssl": False,
                },
            )
            await hass.async_block_till_done()

        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "reconfigure_successful"
        assert entry.data["host"] == "https://kuvasz.example.com"
        assert entry.data["api_key"] == "new-api-key"
        assert entry.data["verify_ssl"] is False
        assert entry.unique_id == "https://kuvasz.example.com"
        # Untouched settings survive the reconfigure.
        assert entry.data["selected_monitors"] == ALL_MONITOR_KEYS
        mock_setup_entry.assert_called_once()

    async def test_empty_api_key_clears_it(self, hass, mock_setup_entry):
        entry = _make_existing_entry(hass)
        result = await entry.start_reconfigure_flow(hass)

        with _patched_client():
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {"host": "http://kuvasz.local:8080", "verify_ssl": True},
            )
            await hass.async_block_till_done()

        assert result["reason"] == "reconfigure_successful"
        assert entry.data["api_key"] is None

    async def test_aborts_when_host_belongs_to_another_entry(self, hass):
        entry = _make_existing_entry(hass)
        _make_existing_entry(hass, host="http://other.local:8080")
        hass.config_entries.async_update_entry(
            hass.config_entries.async_entries(DOMAIN)[1],
            unique_id="http://other.local:8080",
        )
        result = await entry.start_reconfigure_flow(hass)

        with _patched_client():
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {"host": "http://other.local:8080", "verify_ssl": True},
            )

        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "already_configured"
        assert entry.data["host"] == "http://kuvasz.local:8080"

    async def _reconfigure_with_device(self, hass, device_name, host):
        """Reconfigure an entry whose http_1 device was last seen as `device_name`."""
        return await self._reconfigure_with_devices(hass, {"http_1": device_name}, host)

    async def _reconfigure_with_devices(self, hass, device_names, host):
        """Reconfigure a not-loaded entry whose devices carry `device_names`."""
        entry = _make_existing_entry(hass)
        for key, name in device_names.items():
            dr.async_get(hass).async_get_or_create(
                config_entry_id=entry.entry_id,
                identifiers={(DOMAIN, f"{entry.entry_id}_{key}")},
                name=name,
            )
        result = await entry.start_reconfigure_flow(hass)
        with _patched_client():
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {"host": host, "verify_ssl": True}
            )
            await hass.async_block_till_done()
        return entry, result

    async def _reconfigure_loaded(self, hass, known_monitors, host):
        """Reconfigure a loaded entry whose coordinator last saw `known_monitors`."""
        entry = _make_existing_entry(hass)
        entry.mock_state(hass, config_entries.ConfigEntryState.LOADED)
        entry.runtime_data = MagicMock()
        entry.runtime_data.data.monitors = known_monitors
        result = await entry.start_reconfigure_flow(hass)
        with (
            _patched_client(),
            patch(
                "custom_components.kuvasz_uptime.async_unload_entry",
                return_value=True,
            ),
        ):
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {"host": host, "verify_ssl": True}
            )
            await hass.async_block_till_done()
        return entry, result

    async def test_moved_instance_is_accepted(self, hass, mock_setup_entry):
        entry, result = await self._reconfigure_with_device(
            hass, HTTP_MONITOR_UP["name"], "http://10.0.0.7:8080"
        )

        assert result["reason"] == "reconfigure_successful"
        assert entry.data["host"] == "http://10.0.0.7:8080"

    async def test_device_named_after_a_display_name_matches(
        self, hass, mock_setup_entry
    ):
        """Devices carry the display name of their monitor, if it has one."""
        monitors = [{**HTTP_MONITOR_UP, "displayName": "Shop"}, PUSH_MONITOR_UP]
        with patch(f"{__name__}.ALL_MONITORS", monitors):
            entry, result = await self._reconfigure_with_device(
                hass, "Shop", "http://10.0.0.7:8080"
            )

        assert result["reason"] == "reconfigure_successful"
        assert entry.data["host"] == "http://10.0.0.7:8080"

    async def test_different_instance_aborts(self, hass, mock_setup_entry):
        entry, result = await self._reconfigure_with_device(
            hass, "Another Instance's Monitor", "http://other.local:8080"
        )

        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "different_instance"
        assert entry.data["host"] == "http://kuvasz.local:8080"
        mock_setup_entry.assert_not_called()

    async def test_one_coincidental_name_is_not_enough(self, hass, mock_setup_entry):
        """Two unrelated instances may share a monitor; most must match."""
        entry, result = await self._reconfigure_with_devices(
            hass,
            {"http_1": HTTP_MONITOR_UP["name"], "push_20": "Their Cron Job"},
            "http://other.local:8080",
        )

        assert result["reason"] == "different_instance"
        assert entry.data["host"] == "http://kuvasz.local:8080"

    async def test_loaded_entry_matches_renamed_monitors_by_creation_time(
        self, hass, mock_setup_entry
    ):
        # Same instants, rendered in another timezone by the moved instance.
        known = [
            {**m, "name": f"Old {m['name']}", "createdAt": "2024-01-01T02:00:00+02:00"}
            for m in ALL_MONITORS
        ]
        entry, result = await self._reconfigure_loaded(
            hass, known, "http://10.0.0.7:8080"
        )

        assert result["reason"] == "reconfigure_successful"
        assert entry.data["host"] == "http://10.0.0.7:8080"

    async def test_loaded_entry_rejects_same_names_created_at_other_times(
        self, hass, mock_setup_entry
    ):
        known = [{**m, "createdAt": "2023-05-05T10:00:00Z"} for m in ALL_MONITORS]
        entry, result = await self._reconfigure_loaded(
            hass, known, "http://other.local:8080"
        )

        assert result["reason"] == "different_instance"
        assert entry.data["host"] == "http://kuvasz.local:8080"

    async def test_flow_in_progress_for_new_host_does_not_abort(
        self, hass, mock_setup_entry
    ):
        entry = _make_existing_entry(hass)
        with _patched_client():
            pending = await _start_flow(hass)
            pending = await hass.config_entries.flow.async_configure(
                pending["flow_id"],
                {**CREDENTIALS, "name": "Other", "host": "http://10.0.0.7:8080"},
            )
        assert pending["step_id"] == "monitors"

        result = await entry.start_reconfigure_flow(hass)
        with _patched_client():
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {"host": "http://10.0.0.7:8080", "verify_ssl": True}
            )
            await hass.async_block_till_done()

        assert result["reason"] == "reconfigure_successful"
        assert entry.data["host"] == "http://10.0.0.7:8080"

    async def test_same_host_skips_instance_check(self, hass, mock_setup_entry):
        _, result = await self._reconfigure_with_device(
            hass, "Another Instance's Monitor", "http://kuvasz.local:8080"
        )

        assert result["reason"] == "reconfigure_successful"

    async def test_connection_error_keeps_form_with_input(self, hass):
        entry = _make_existing_entry(hass)
        result = await entry.start_reconfigure_flow(hass)

        with _patched_client(settings_error=KuvaszApiError("down")):
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {"host": "http://typo.local:8080", "verify_ssl": True},
            )

        assert result["type"] == FlowResultType.FORM
        assert result["errors"] == {"base": "cannot_connect"}
        host_key = next(k for k in result["data_schema"].schema if str(k) == "host")
        assert host_key.description == {"suggested_value": "http://typo.local:8080"}
        assert entry.data["host"] == "http://kuvasz.local:8080"
