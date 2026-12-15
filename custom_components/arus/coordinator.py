"""DataUpdateCoordinator for ARUS Flood Outlook."""

from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Any

from arus import (
    ArusClient,
    ArusError,
    BasinContext,
    BasinGrid,
    BasinGridSummary,
    PointFloodSample,
    ShelterSummary,
    WeatherWarning,
    haversine_km,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_BASE_URL,
    CONF_ENABLE_ARUS,
    DEFAULT_BASE_URL,
    DEFAULT_ENABLE_ARUS,
    DOMAIN,
    UPDATE_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)

type ArusConfigEntry = ConfigEntry[ArusCoordinator]


@dataclass(slots=True)
class ArusData:
    """Combined snapshot from official Malaysian feeds and ARUS physics outlook."""

    latitude: float
    longitude: float
    shelters: ShelterSummary
    warnings: list[WeatherWarning]
    context: BasinContext | None
    grid_summary: BasinGridSummary | None
    point_sample: PointFloodSample | None
    grid: BasinGrid | None
    water_levels: WaterLevelSummary | None = None
    alerts: AlertsSummary | None = None


class ArusCoordinator(DataUpdateCoordinator[ArusData]):
    """Coordinate updates from JKM, METMalaysia, and ARUS."""

    config_entry: ArusConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ArusConfigEntry) -> None:
        """Initialize the ARUS coordinator."""
        self.config_entry = entry
        options = {**entry.data, **entry.options}
        self.latitude = float(options.get(CONF_LATITUDE, hass.config.latitude))
        self.longitude = float(options.get(CONF_LONGITUDE, hass.config.longitude))
        self.enable_arus = bool(options.get(CONF_ENABLE_ARUS, DEFAULT_ENABLE_ARUS))
        self.base_url = str(options.get(CONF_BASE_URL, DEFAULT_BASE_URL)).rstrip("/")

        session = async_get_clientsession(hass)
        self.client = ArusClient(session=session, base_url=self.base_url)

        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=UPDATE_INTERVAL,
        )

    async def _async_update_data(self) -> ArusData:
        """Fetch official feeds first, then optional cycle-gated ARUS outlook."""
        try:
            shelters = await self.client.get_shelters(
                lat=self.latitude,
                lon=self.longitude,
            )
            warnings = await self.client.get_weather_warnings()
        except ArusError as err:
            raise UpdateFailed(f"Failed fetching official flood/weather feeds: {err}") from err

        context: BasinContext | None = None
        grid: BasinGrid | None = None
        grid_summary: BasinGridSummary | None = None
        point_sample: PointFloodSample | None = None
        water_levels: WaterLevelSummary | None = None
        alerts: AlertsSummary | None = None

        if self.enable_arus:
            try:
                context = await self.client.get_context(self.latitude, self.longitude)
                if context.basin_id:
                    grid = await self.client.get_basin_grid(
                        context.basin_id,
                        cycle_iso=context.cycle_iso,
                    )
                    grid_summary = grid.summarize()
                    point_sample = grid.sample_point(self.latitude, self.longitude)
            except ArusError as err:
                # Degrade gracefully if ARUS is temporarily unreachable; official feeds still work
                _LOGGER.warning("ARUS outlook unavailable (official feeds still active): %s", err)

            try:
                water_levels = await self.client.get_water_levels(
                    lat=self.latitude,
                    lon=self.longitude,
                )
            except ArusError as err:
                _LOGGER.debug("ARUS water levels unavailable: %s", err)

            try:
                alerts = await self.client.get_alerts(
                    lat=self.latitude,
                    lon=self.longitude,
                )
            except ArusError as err:
                _LOGGER.debug("ARUS flash flood alerts unavailable: %s", err)

        return ArusData(
            latitude=self.latitude,
            longitude=self.longitude,
            shelters=shelters,
            warnings=warnings,
            context=context,
            grid_summary=grid_summary,
            point_sample=point_sample,
            grid=grid,
            water_levels=water_levels,
            alerts=alerts,
        )

    def get_card_payload(self, lat: float | None = None, lon: float | None = None) -> dict[str, Any]:
        """Build a compact JSON payload for the Lovelace card via WebSocket."""
        data = self.data
        if data is None:
            return {"ready": False}
        ref_lat = lat if lat is not None else data.latitude
        ref_lon = lon if lon is not None else data.longitude

        point = data.grid.sample_point(ref_lat, ref_lon) if data.grid else data.point_sample

        # Dynamically recompute shelter distances relative to active (ref_lat, ref_lon)
        ranked_shelters: list[tuple[float, dict[str, Any]]] = []
        for s in data.shelters.shelters:
            dist = (
                round(haversine_km(ref_lat, ref_lon, s.latitude, s.longitude), 2)
                if s.latitude and s.longitude
                else s.distance_km
            )
            sort_key = dist if dist is not None else float("inf")
            ranked_shelters.append(
                (
                    sort_key,
                    {
                        "id": s.id,
                        "name": s.name,
                        "lat": s.latitude,
                        "lon": s.longitude,
                        "state": s.state,
                        "district": s.district,
                        "disaster_type": s.disaster_type,
                        "victims": s.victims,
                        "capacity_pct": s.capacity_pct,
                        "distance_km": dist,
                    },
                )
            )
        ranked_shelters.sort(key=lambda item: item[0])
        nearest_pps = [item[1] for item in ranked_shelters[:20]]

        grid_payload: dict[str, Any] | None = None
        if data.grid is not None:
            # Quantize depths in cm (integers) to keep WS payload compact
            grid_payload = {
                "basin_id": data.grid.basin_id,
                "cols": data.grid.cols,
                "rows": data.grid.rows,
                "bounds": list(data.grid.wgs84_bounds),
                "threshold_m": data.grid.threshold_m,
                "depth_cm": [int(round(d * 100)) for d in data.grid.max_depth_m],
            }

        gauges = (
            [
                {
                    "id": g.station_id,
                    "name": g.name,
                    "river": g.river,
                    "lat": g.latitude,
                    "lon": g.longitude,
                    "level_m": g.level_m,
                    "normal_m": g.normal_m,
                    "alert_m": g.alert_m,
                    "warning_m": g.warning_m,
                    "danger_m": g.danger_m,
                    "status": g.status,
                    "trend": g.trend,
                    "delta_1h_m": g.delta_1h_m,
                    "distance_km": (
                        round(haversine_km(ref_lat, ref_lon, g.latitude, g.longitude), 2)
                        if g.latitude and g.longitude
                        else g.distance_km
                    ),
                }
                for g in sorted(
                    data.water_levels.stations,
                    key=lambda st: (
                        haversine_km(ref_lat, ref_lon, st.latitude, st.longitude)
                        if st.latitude and st.longitude
                        else float("inf")
                    ),
                )[:25]
            ]
            if data.water_levels
            else []
        )

        flash_alerts = (
            [
                {
                    "id": a.event_id,
                    "label": a.label,
                    "lat": a.latitude,
                    "lon": a.longitude,
                    "tier": a.tier,
                    "trigger_label": a.trigger_label,
                    "peak_mm_hr": a.peak_mm_hr,
                    "peak_3h_mm": a.peak_3h_mm,
                    "peak_6h_mm": a.peak_6h_mm,
                    "peak_12h_mm": a.peak_12h_mm,
                    "peak_24h_mm": a.peak_24h_mm,
                    "radius_km": a.radius_km,
                    "distance_km": (
                        round(haversine_km(ref_lat, ref_lon, a.latitude, a.longitude), 2)
                        if a.latitude and a.longitude
                        else a.distance_km
                    ),
                }
                for a in sorted(
                    data.alerts.alerts,
                    key=lambda al: (
                        haversine_km(ref_lat, ref_lon, al.latitude, al.longitude)
                        if al.latitude and al.longitude
                        else float("inf")
                    ),
                )[:20]
            ]
            if data.alerts
            else []
        )

        return {
            "ready": True,
            "lat": ref_lat,
            "lon": ref_lon,
            "basin_id": data.context.basin_id if data.context else None,
            "cycle_iso": data.context.cycle_iso if data.context else None,
            "antecedent_rain_mm": data.context.antecedent_rain_mm if data.context else None,
            "local_depth_m": point.depth_m if point is not None else None,
            "risk_level": point.risk_level if point is not None else None,
            "basin_peak_m": data.grid_summary.peak_depth_m if data.grid_summary is not None else None,
            "flooded_area_km2": data.grid_summary.flooded_area_km2 if data.grid_summary is not None else None,
            "active_flood_pps_count": data.shelters.active_flood_pps_count,
            "total_flood_victims": data.shelters.total_flood_victims,
            "shelters": nearest_pps,
            "gauges": gauges,
            "flash_alerts_summary": (
                {
                    "now_warnings": data.alerts.now_warnings,
                    "now_watches": data.alerts.now_watches,
                    "peak_3h_warnings": data.alerts.peak_3h_warnings,
                }
                if data.alerts
                else {"now_warnings": 0, "now_watches": 0, "peak_3h_warnings": 0}
            ),
            "flash_alerts": flash_alerts,
            "warnings": [
                {
                    "title_en": w.title_en,
                    "title_bm": w.title_bm,
                    "valid_to": w.valid_to,
                }
                for w in data.warnings[:5]
            ],
            "grid": grid_payload,
        }
