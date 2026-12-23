"""Manifest, version sync, brand asset, and translation parity tests."""

from __future__ import annotations

import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
COMP = ROOT / "custom_components" / "arus"

ALLOWED_BRAND_FILES = {
    "icon.png",
    "icon@2x.png",
    "logo.png",
    "logo@2x.png",
    "dark_icon.png",
    "dark_icon@2x.png",
    "dark_logo.png",
    "dark_logo@2x.png",
}


def test_manifest_hassfest_key_order_and_version_sync() -> None:
    """Verify Hassfest key sorting and synchronized versions across files."""
    manifest = json.loads((COMP / "manifest.json").read_text(encoding="utf-8"))
    keys = list(manifest.keys())
    assert keys[:2] == ["domain", "name"]
    assert keys[2:] == sorted(keys[2:])

    version = manifest["version"]
    const_text = (COMP / "const.py").read_text(encoding="utf-8")
    assert f'VERSION = "{version}"' in const_text

    card_text = (COMP / "frontend" / "arus-card.js").read_text(encoding="utf-8")
    m = re.search(r'CARD_VERSION\s*=\s*"([^"]+)"', card_text)
    assert m is not None and m.group(1) == version


def test_brand_assets_strictness() -> None:
    """Brand folder must contain only the 8 allowed raster PNG files."""
    brand_dir = COMP / "brand"
    actual = {p.name for p in brand_dir.iterdir() if p.is_file()}
    assert actual == ALLOWED_BRAND_FILES


def test_strings_and_en_translations_in_sync() -> None:
    """strings.json, en.json, and ms.json must stay in sync."""
    strings = json.loads((COMP / "strings.json").read_text(encoding="utf-8"))
    en = json.loads((COMP / "translations" / "en.json").read_text(encoding="utf-8"))
    ms = json.loads((COMP / "translations" / "ms.json").read_text(encoding="utf-8"))
    assert strings == en

    def _shape(obj: dict) -> dict:
        return {k: _shape(v) if isinstance(v, dict) else None for k, v in obj.items()}

    assert _shape(en) == _shape(ms)


def test_icons_json_has_no_duplicate_keys() -> None:
    """icons.json must not contain duplicate JSON keys."""

    def _no_dupes(pairs: list[tuple[str, object]]) -> dict[str, object]:
        out: dict[str, object] = {}
        for k, v in pairs:
            assert k not in out, f"Duplicate key in icons.json: {k}"
            out[k] = v
        return out

    json.loads(
        (COMP / "icons.json").read_text(encoding="utf-8"),
        object_pairs_hook=_no_dupes,
    )


def test_platform_parallel_updates() -> None:
    """All entity platforms must declare PARALLEL_UPDATES."""
    from custom_components.arus import binary_sensor, sensor

    assert sensor.PARALLEL_UPDATES == 0
    assert binary_sensor.PARALLEL_UPDATES == 0
