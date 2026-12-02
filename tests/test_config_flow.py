"""Tests for ARUS Flood Outlook config and options flow."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from arus import ArusConnectionError, ArusError
from homeassistant import config_entries
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.arus.const import (
    CONF_BASE_URL,
    CONF_ENABLE_ARUS,
    DEFAULT_BASE_URL,
    DOMAIN,
)


async def test_user_flow_success(hass, sample_shelters, sample_context) -> None:
    """Test successful user configuration flow."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    # Ensure configurable polling interval is not exposed
    assert "scan_interval" not in result["data_schema"].schema

    with (
        patch("custom_components.arus.config_flow.ArusClient") as mock_client_cls,
        patch("custom_components.arus.async_setup_entry", return_value=True),
    ):
        client = mock_client_cls.return_value
        client.get_shelters = AsyncMock(return_value=sample_shelters)
        client.get_context = AsyncMock(return_value=sample_context)

        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_NAME: "Home ARUS",
                "location": {CONF_LATITUDE: 3.009, CONF_LONGITUDE: 101.787},
                CONF_ENABLE_ARUS: True,
                CONF_BASE_URL: DEFAULT_BASE_URL,
            },
        )

    assert result2["type"] is FlowResultType.CREATE_ENTRY
    assert result2["title"] == "Home ARUS"
    assert result2["data"] == {
        CONF_NAME: "Home ARUS",
        CONF_LATITUDE: 3.009,
        CONF_LONGITUDE: 101.787,
        CONF_ENABLE_ARUS: True,
        CONF_BASE_URL: DEFAULT_BASE_URL,
    }


async def test_user_flow_invalid_url(hass) -> None:
    """Test rejecting non-http/https base URLs."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_NAME: "Home ARUS",
            "location": {CONF_LATITUDE: 3.009, CONF_LONGITUDE: 101.787},
            CONF_ENABLE_ARUS: True,
            CONF_BASE_URL: "javascript:alert(1)",
        },
    )
    assert result2["type"] is FlowResultType.FORM
    assert result2["errors"] == {CONF_BASE_URL: "invalid_url"}


async def test_user_flow_cannot_connect(hass) -> None:
    """Test connection error handling during setup."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with patch("custom_components.arus.config_flow.ArusClient") as mock_client_cls:
        mock_client_cls.return_value.get_shelters = AsyncMock(
            side_effect=ArusConnectionError("timeout")
        )
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_NAME: "Home ARUS",
                "location": {CONF_LATITUDE: 3.009, CONF_LONGITUDE: 101.787},
                CONF_ENABLE_ARUS: True,
                CONF_BASE_URL: DEFAULT_BASE_URL,
            },
        )
    assert result2["type"] is FlowResultType.FORM
    assert result2["errors"] == {"base": "cannot_connect"}


async def test_user_flow_unexpected_error(hass) -> None:
    """Test unexpected exception handling during setup."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with patch("custom_components.arus.config_flow.ArusClient") as mock_client_cls:
        mock_client_cls.return_value.get_shelters = AsyncMock(
            side_effect=RuntimeError("boom")
        )
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_NAME: "Home ARUS",
                "location": {CONF_LATITUDE: 3.009, CONF_LONGITUDE: 101.787},
                CONF_ENABLE_ARUS: True,
                CONF_BASE_URL: DEFAULT_BASE_URL,
            },
        )
    assert result2["type"] is FlowResultType.FORM
    assert result2["errors"] == {"base": "unknown"}


async def test_user_flow_duplicate_aborts(hass, sample_shelters, sample_context) -> None:
    """Test duplicate coordinate setup aborts."""
    existing = MockConfigEntry(
        domain=DOMAIN,
        unique_id="3.009_101.787",
        data={
            CONF_NAME: "Home ARUS",
            CONF_LATITUDE: 3.009,
            CONF_LONGITUDE: 101.787,
            CONF_ENABLE_ARUS: True,
            CONF_BASE_URL: DEFAULT_BASE_URL,
        },
    )
    existing.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with patch("custom_components.arus.config_flow.ArusClient") as mock_client_cls:
        client = mock_client_cls.return_value
        client.get_shelters = AsyncMock(return_value=sample_shelters)
        client.get_context = AsyncMock(return_value=sample_context)

        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_NAME: "Duplicate",
                "location": {CONF_LATITUDE: 3.009, CONF_LONGITUDE: 101.787},
                CONF_ENABLE_ARUS: True,
                CONF_BASE_URL: DEFAULT_BASE_URL,
            },
        )
    assert result2["type"] is FlowResultType.ABORT
    assert result2["reason"] == "already_configured"


async def test_options_flow_validates_and_saves(hass, sample_context) -> None:
    """Test options flow validates URL/connection and omits scan_interval."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="3.009_101.787",
        data={
            CONF_NAME: "Home ARUS",
            CONF_LATITUDE: 3.009,
            CONF_LONGITUDE: 101.787,
            CONF_ENABLE_ARUS: True,
            CONF_BASE_URL: DEFAULT_BASE_URL,
        },
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert "scan_interval" not in result["data_schema"].schema

    # Invalid URL rejected
    bad = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_ENABLE_ARUS: True, CONF_BASE_URL: "ftp://invalid"},
    )
    assert bad["type"] is FlowResultType.FORM
    assert bad["errors"] == {CONF_BASE_URL: "invalid_url"}

    # Connection error rejected
    with patch("custom_components.arus.config_flow.ArusClient") as mock_client_cls:
        mock_client_cls.return_value.get_context = AsyncMock(
            side_effect=ArusError("offline")
        )
        err_res = await hass.config_entries.options.async_configure(
            result["flow_id"],
            {CONF_ENABLE_ARUS: True, CONF_BASE_URL: "https://custom.arus.local"},
        )
    assert err_res["type"] is FlowResultType.FORM
    assert err_res["errors"] == {"base": "unknown"}

    # Valid submission succeeds
    with (
        patch("custom_components.arus.config_flow.ArusClient") as mock_client_cls,
        patch("custom_components.arus.async_setup_entry", return_value=True),
    ):
        mock_client_cls.return_value.get_context = AsyncMock(return_value=sample_context)
        ok = await hass.config_entries.options.async_configure(
            result["flow_id"],
            {CONF_ENABLE_ARUS: False, CONF_BASE_URL: DEFAULT_BASE_URL},
        )
    assert ok["type"] is FlowResultType.CREATE_ENTRY
    assert ok["data"] == {
        CONF_ENABLE_ARUS: False,
        CONF_BASE_URL: DEFAULT_BASE_URL,
    }
