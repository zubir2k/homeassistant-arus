"""Tests for the bundled ARUS Flood Outlook Lovelace card and registration."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from custom_components.arus import card_registration

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "custom_components" / "arus" / "frontend"


def test_bundled_card_assets_and_security_guards() -> None:
    """Verify bundled card/Leaflet assets exist, unused img/ is gone, and card guards are present."""
    assert (FRONTEND_DIR / "arus-card.js").is_file()
    assert (FRONTEND_DIR / "leaflet.js").is_file()
    assert (FRONTEND_DIR / "leaflet.css").is_file()
    assert not (FRONTEND_DIR / "img").exists()

    js = (FRONTEND_DIR / "arus-card.js").read_text(encoding="utf-8")
    assert 'customElements.define("arus-card"' in js
    assert 'customElements.define("arus-card-editor"' in js
    assert "import.meta.url" in js
    assert "safeUrl" in js
    assert "numCoord" in js
    assert "OpenStreetMap" in js


async def test_register_card_storage_mode_creates_and_updates(monkeypatch) -> None:
    """Card registration registers static path and syncs Lovelace storage resource."""
    resources = MagicMock()
    resources.loaded = True
    resources.async_items.return_value = []
    resources.async_create_item = AsyncMock()
    resources.async_update_item = AsyncMock()
    resources.async_delete_item = AsyncMock()

    hass = MagicMock()
    hass.data = {"lovelace": SimpleNamespace(resource_mode="storage", resources=resources)}
    hass.http.async_register_static_paths = AsyncMock()
    hass.async_add_executor_job = AsyncMock(side_effect=lambda fn, *args: fn(*args))

    monkeypatch.setattr(
        card_registration,
        "async_get_integration",
        AsyncMock(return_value=SimpleNamespace(version="0.1.4")),
    )

    await card_registration.async_register_card(hass)
    # Second call should be a no-op (idempotent per HA startup)
    await card_registration.async_register_card(hass)

    hass.http.async_register_static_paths.assert_awaited_once()
    resources.async_create_item.assert_awaited_once()
    created = resources.async_create_item.await_args.args[0]
    assert created["res_type"] == "module"
    assert created["url"].startswith("/arus/arus-card.js?v=0.1.4-")

    # Unregister cleans up matching Lovelace storage resource
    resources.async_items.return_value = [{"id": "res-1", "url": created["url"], "type": "module"}]
    await card_registration.async_unregister_card(hass)
    resources.async_delete_item.assert_awaited_once_with("res-1")


async def test_register_card_yaml_mode_fallback_and_dedup(monkeypatch) -> None:
    """YAML Lovelace mode falls back to add_extra_js_url, and no-http exits cleanly."""
    # Guard when hass.http is None
    hass_no_http = MagicMock()
    hass_no_http.data = {}
    hass_no_http.http = None
    await card_registration.async_register_card(hass_no_http)
    assert card_registration._REGISTERED_KEY not in hass_no_http.data

    # YAML mode fallback
    hass = MagicMock()
    hass.data = {"lovelace": {"mode": "yaml", "resources": None}}
    hass.http.async_register_static_paths = AsyncMock()
    hass.async_add_executor_job = AsyncMock(side_effect=lambda fn, *args: fn(*args))

    monkeypatch.setattr(
        card_registration,
        "async_get_integration",
        AsyncMock(return_value=SimpleNamespace(version="0.1.4")),
    )
    added: list[str] = []
    monkeypatch.setattr(
        "homeassistant.components.frontend.add_extra_js_url",
        lambda _hass, url: added.append(url),
    )

    await card_registration.async_register_card(hass)
    assert len(added) == 1
    assert added[0].startswith("/arus/arus-card.js?v=0.1.4-")
