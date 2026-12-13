"""Tests for Kuvasz Uptime diagnostics."""

from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)

from tests.conftest import setup_full_integration


async def test_diagnostics(hass, hass_client, snapshot):
    entry = await setup_full_integration(hass, [])

    diagnostics = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    assert diagnostics == snapshot


async def test_secrets_and_logs_are_removed(hass, hass_client):
    entry = await setup_full_integration(hass, [])

    diagnostics = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    assert diagnostics["entry"]["data"]["api_key"] == "**REDACTED**"
    assert diagnostics["entry"]["data"]["host"] == "**REDACTED**"
    http = next(m for m in diagnostics["monitors"] if m["_type"] == "http")
    assert http["url"] == "**REDACTED**"
    assert http["requestHeaders"] == "**REDACTED**"
    down = next(m for m in diagnostics["monitors"] if m["name"] == "Down Service")
    assert down["uptimeError"] == "**REDACTED**"
    assert down["sslError"] == "**REDACTED**"
    push = next(m for m in diagnostics["monitors"] if m["_type"] == "push")
    assert push["clientSecret"] == "**REDACTED**"
    dns = next(m for m in diagnostics["monitors"] if m["_type"] == "dns")
    assert dns["resolverHost"] == "**REDACTED**"
    docker = next(m for m in diagnostics["monitors"] if m["_type"] == "docker")
    assert docker["dockerHost"] == "**REDACTED**"
    assert "latencyLogs" not in diagnostics["stats"]["http_1"]
    assert diagnostics["connectivity_check"]["targets"] == "**REDACTED**"
    assert diagnostics["connectivity_check"]["state"] == "UP"
    assert "metricsLogs" not in diagnostics["stats"]["docker_60"]
    assert diagnostics["stats"]["http_1"]["latencyStats"]["averageLatencyInMs"] == 123


async def test_meta_values_keep_only_their_keys(hass, hass_client):
    """The keys help to debug a template; the values can be anything."""
    entry = await setup_full_integration(hass, [])

    diagnostics = await get_diagnostics_for_config_entry(hass, hass_client, entry)

    http = next(m for m in diagnostics["monitors"] if m["name"] == "My Website")
    assert http["metaValues"] == {"host": "**REDACTED**", "customer": "**REDACTED**"}
    # The rendered targets would repeat the values.
    assert http["resolvedUrl"] == "**REDACTED**"
    tcp = next(m for m in diagnostics["monitors"] if m["_type"] == "tcp")
    assert tcp["metaValues"] == {}
    assert tcp["resolvedHost"] == "**REDACTED**"
    docker = next(m for m in diagnostics["monitors"] if m["_type"] == "docker")
    assert docker["metaValues"] == {"app": "**REDACTED**"}
    assert docker["resolvedContainer"] == "**REDACTED**"
    # Older versions don't send meta values at all.
    push = next(m for m in diagnostics["monitors"] if m["_type"] == "push")
    assert "metaValues" not in push
