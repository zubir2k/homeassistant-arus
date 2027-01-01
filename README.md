![ARUS Flood Outlook](custom_components/arus/brand/logo.png)

[![GitHub Repo stars](https://raw.githubusercontent.com/zubir2k/homeassistant-arus/badges/stars.svg)](https://github.com/zubir2k/homeassistant-arus/stargazers)
[![hacs_badge](https://raw.githubusercontent.com/zubir2k/homeassistant-arus/badges/hacs-default.svg)](https://github.com/hacs/default)
[![hacs_badge](https://raw.githubusercontent.com/zubir2k/homeassistant-arus/badges/hacs-integration.svg)](https://github.com/hacs/integration)
[![Download Count](https://raw.githubusercontent.com/zubir2k/homeassistant-arus/badges/installs.svg)](https://analytics.home-assistant.io/)
[![Buy](https://raw.githubusercontent.com/zubir2k/homeassistant-arus/badges/belanja-coffee.svg)](https://zubirco.de/buymecoffee)
[![GitHub Release](https://raw.githubusercontent.com/zubir2k/homeassistant-arus/badges/release.svg)](https://github.com/zubir2k/homeassistant-arus/releases/)

> [!Note]
> Requires Home Assistant 2024.11 or newer. On Home Assistant 2026.11+ it installs from **Settings > Marketplace**.

**ARUS Flood Outlook** integrates Malaysian flood risk forecasting, active **JKM InfoBencana** relief centers (PPS), and **METMalaysia** weather warnings into Home Assistant, complete with an interactive Lovelace map card.

## Features

- **Official Malaysian Feeds First**: Queries **JKM InfoBencana** for live PPS relief centers and **MET Malaysia** for weather warnings directly (polled every 30 minutes).
- **ARUS Physics Flood Outlook**: Connects to `arus.mata.ngo` (or a self-hosted `arus-api` instance) for river-basin context, antecedent rainfall, and `cycle_iso`-cached 128×128 flood depth grids across 34 Malaysian river basins.
- **9 Sensors & 2 Binary Sensors**:
  - `Flood risk` (`low`, `moderate`, `high`, `danger`), `Local flood depth`, `Basin peak depth`, `Antecedent rainfall`, `Basin flooded area`
  - `Active flood PPS`, `Active flood victims`, `Nearest PPS distance`, `Weather warnings`
  - `Flood alert` and `Weather warning active` binary sensors
- **Bundled Lovelace Card (`arus-card`)**:
  - Interactive Leaflet map (bundled locally, zero external CDN) with on-demand flood depth overlay, peak flood focus, and PPS markers.
  - `Home` (`zone.home`) and logged-in `person.*` switcher pills with dynamic shelter distance recalculation.
  - Nearest PPS rows with `i` (JKM InfoBencana), `Map`, and native `Navigate` buttons.
  - Full visual card editor (`arus-card-editor`).
- **Diagnostics Support**: Download privacy-redacted diagnostics from **Settings > Devices & services**.

> [!Important]
> ARUS flood depth outputs are screening simulations using open terrain and NWP weather feeds. Always follow official JPS PublicInfoBanjir and METMalaysia alerts.

## Installation

### HACS / Marketplace (Recommended)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=zubir2k&repository=homeassistant-arus&category=integration)

1. Open **HACS** (or **Settings > Marketplace** on Home Assistant 2026.11+) and search for **ARUS Flood Outlook** (or click the badge above; if it doesn't appear yet, add `https://github.com/zubir2k/homeassistant-arus` as a custom repository of type **Integration** as a fallback).
2. Download **ARUS Flood Outlook** and restart Home Assistant.

### Manual

Copy `custom_components/arus` into your Home Assistant `config/custom_components/arus` directory and restart Home Assistant.

## Setup

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=arus)

1. Go to **Settings > Devices & services > Add integration** and search for **ARUS Flood Outlook**.
2. Pick your **Location** (defaults to Home), optionally toggle **ARUS flood simulation outlook** or set a custom `base_url`, and save.

## Dashboard Card

![ARUS Flood Outlook Card](assets/card-preview.png)

Add the **ARUS Flood Outlook** card from the dashboard card picker (or in YAML):

```yaml
type: custom:arus-card
title: ARUS Flood Outlook
max_pps: 3
show_map: true
show_depth_layer: true
show_warnings: true
```

## Example Automation

Send a mobile notification whenever local flood risk becomes elevated:

```yaml
alias: "ARUS Flood Risk Alert"
triggers:
  - trigger: state
    entity_id: binary_sensor.arus_flood_outlook_flood_alert
    to: "on"
actions:
  - action: notify.mobile_app_phone
    data:
      title: "Flood Risk Alert"
      message: >-
        Flood risk is {{ states('sensor.arus_flood_outlook_flood_risk') }}
        (est. depth {{ states('sensor.arus_flood_outlook_local_flood_depth') }} m).
        Nearest PPS is {{ states('sensor.arus_flood_outlook_nearest_pps_distance') }} km away.
```

## 🗑️ Removal

1. Go to **Settings > Devices & services**, select **ARUS Flood Outlook**, and choose **Delete**.
2. Remove **ARUS Flood Outlook** from HACS (or delete `config/custom_components/arus`).
3. Restart Home Assistant.

## 🎖️ Credits & Attribution

- [ARUS](https://github.com/farhan-syah/arus) by Farhan Syah for the open-source flood simulation platform.
- **JKM InfoBencana** for live PPS relief center data.
- **METMalaysia** & **data.gov.my** for official weather warnings (CC BY 4.0).
- Powered by the [`python-arus`](https://pypi.org/project/python-arus/) async Python client library.

## 📢 Join us

<a href="https://home-assistant.my/projects.html">
  <picture>
    <source media="(prefers-color-scheme: dark)"
      srcset="https://home-assistant.my/badge/ha-malaysia-dark.png">
    <source media="(prefers-color-scheme: light)"
      srcset="https://home-assistant.my/badge/ha-malaysia.png">
    <img alt="Home Assistant Malaysia"
      src="https://home-assistant.my/badge/ha-malaysia.png" width="220">
  </picture>
</a>

## 📄 License

Licensed under the [MIT License](LICENSE).
