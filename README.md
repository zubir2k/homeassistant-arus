![ARUS Flood Outlook](custom_components/arus/brand/logo@2x.png)

[![GitHub Repo stars](https://img.shields.io/github/stars/zubir2k/homeassistant-arus?style=social)](https://github.com/zubir2k/homeassistant-arus/stargazers)
[![hacs_badge](https://img.shields.io/badge/HACS-Integration-41BDF5.svg)](https://github.com/hacs/integration)
![GitHub all releases](https://img.shields.io/badge/dynamic/json?color=41BDF5&logo=home-assistant&label=Download%20Count&suffix=%20installs&cacheSeconds=15600&url=https://analytics.home-assistant.io/custom_integrations.json&query=$.arus.total)
[![Buy](https://img.shields.io/badge/Belanja-Coffee-yellow.svg)](https://zubirco.de/buymecoffee)
[![GitHub Release](https://img.shields.io/github/release/zubir2k/homeassistant-arus.svg)](https://github.com/zubir2k/homeassistant-arus/releases/)

> [!Note]
> Requires Home Assistant 2024.11 or newer. On Home Assistant 2026.11+ it installs from **Settings > Marketplace**.

**ARUS Flood Outlook** integrates Malaysian flood risk forecasting, active **JKM InfoBencana** relief centers (PPS), and **METMalaysia** weather warnings into Home Assistant, complete with an interactive Lovelace map card.

## Features

- **Official Malaysian Feeds First**: Queries **JKM InfoBencana** (`infobencanajkmv2.jkm.gov.my`) for live PPS relief centers and **METMalaysia** (`api.data.gov.my`) for weather warnings directly.
- **ARUS Physics Flood Outlook**: Connects to `arus.mata.ngo` (or a self-hosted `arus-api` instance) for river-basin context, antecedent rainfall, and `cycle_iso`-cached 128×128 flood depth grids across 34 Malaysian river basins.
- **9 Sensors & 2 Binary Sensors**:
  - `Flood risk` (`low`, `moderate`, `high`, `danger`), `Local flood depth`, `Basin peak depth`, `Antecedent rainfall`, `Basin flooded area`
  - `Active flood PPS`, `Active flood victims`, `Nearest PPS distance`, `Weather warnings`
  - `Flood alert` and `Weather warning active` binary sensors
- **Bundled Lovelace Card (`arus-card`)**:
  - Interactive Leaflet map (bundled locally, zero external CDN) with on-demand flood depth overlay and PPS markers.
  - `Home` (`zone.home`) and logged-in `person.*` switcher pills.
  - Nearest PPS rows with `i` (JKM InfoBencana), `Map`, and native `Navigate` buttons.
  - Full visual card editor (`arus-card-editor`).

> [!Important]
> ARUS flood depth outputs are screening simulations using open terrain and NWP weather feeds. Always follow official JPS PublicInfoBanjir and METMalaysia alerts.

## Installation

### HACS (Recommended)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=zubir2k&repository=homeassistant-arus&category=integration)

1. Click the badge above or add `https://github.com/zubir2k/homeassistant-arus` as a custom repository in HACS (**Integration**).
2. Download **ARUS Flood Outlook** and restart Home Assistant.

### Manual

Copy `custom_components/arus` into your Home Assistant `config/custom_components/arus` directory and restart Home Assistant.

## Setup

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=arus)

1. Go to **Settings > Devices & services > Add integration** and search for **ARUS Flood Outlook**.
2. Pick your **Location** (defaults to Home), optionally toggle **ARUS flood simulation outlook** or set a custom `base_url`, and save.

## Dashboard Card

Add the **ARUS Flood Outlook** card from the dashboard card picker (or in YAML):

```yaml
type: custom:arus-card
title: ARUS Flood Outlook
max_pps: 3
show_map: true
show_depth_layer: true
show_warnings: true
```

## 🗑️ Removal

1. Go to **Settings > Devices & services**, select **ARUS Flood Outlook**, and choose **Delete**.
2. Remove **ARUS Flood Outlook** from HACS (or delete `config/custom_components/arus`).
3. Restart Home Assistant.

## 🎖️ Credits & Attribution

- [ARUS](https://github.com/farhan-syah/arus) (`arus.mata.ngo`) by Farhan Syah for the open-source flood simulation platform.
- **JKM InfoBencana** (`infobencanajkmv2.jkm.gov.my`) for live PPS relief center data.
- **METMalaysia** & **data.gov.my** (`api.data.gov.my`) for official weather warnings (CC BY 4.0).
- Powered by [`python-arus`](https://pypi.org/project/python-arus/).

## 📢 Join us

Join the Malaysian Home Assistant community on [Home Assistant Malaysia](https://www.facebook.com/groups/homeassistantmalaysia).

## 📄 License

Licensed under the [MIT License](LICENSE).
