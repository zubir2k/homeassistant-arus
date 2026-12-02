"""DataUpdateCoordinator for ARUS Flood Outlook."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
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
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_BASE_URL,
    CONF_ENABLE_ARUS,
    CONF_SCAN_INTERVAL,
    DEFAULT_BASE_URL,
    DEFAULT_ENABLE_ARUS,
    DEFAULT_SCAN_INTERVAL_MIN,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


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


class ArusCoordinator(DataUpdateCoordinator[ArusData]):
    """Coordinate updates from JKM, METMalaysia, and ARUS."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.config_entry = entry
        options = {**entry.data, **entry.options}
        self.latitude = float(options.get(CONF_LATITUDE, hass.config.latitude))
        self.longitude = float(options.get(CONF_LONGITUDE, hass.config.longitude))
        self.enable_arus = bool(options.get(CONF_ENABLE_ARUS, DEFAULT_ENABLE_ARUS))
        self.base_url = str(options.get(CONF_BASE_URL, DEFAULT_BASE_URL)).rstrip("/")
        interval_min = int(options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MIN))

        session = async_get_clientsession(hass)
        self.client = ArusClient(session=session, base_url=self.base_url)

        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(minutes=interval_min),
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

        return ArusData(
            latitude=self.latitude,
            longitude=self.longitude,
            shelters=shelters,
            warnings=warnings,
            context=context,
            grid_summary=grid_summary,
            point_sample=point_sample,
            grid=grid,
        )

    def get_card_payload(self, lat: float | None = None, lon: float | None = None) -> dict[str, Any]:
        """Build a compact JSON payload for the Lovelace card via WebSocket."""
        data = self.data
        if data is None:
            return {"ready": False}
        ref_lat = lat if lat is not None else data.latitude
        ref_lon = lon if lon is not None else data.longitude

        point = data.grid.sample_point(ref_lat, ref_lon) if data.grid else data.point_sample
        nearest_pps = [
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
                "distance_km": s.distance_km,
            }
            for s in data.shelters.shelters[:20]
        ]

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

        return {
            "ready": True,
            "lat": ref_lat,
            "lon": ref_lon,
            "basin_id": data.context.basin_id if data.context else None,
            "cycle_iso": data.context.cycle_iso if data.context else None,
            "antecedent_rain_mm": data.context.antecedent_rain_mm if data.context else None,
            "local_depth_m": point.depth_m if point else 0.0,
            "risk_level": point.risk_level if point else "low",
            "basin_peak_m": data.grid_summary.peak_depth_m if data.grid_summary else 0.0,
            "flooded_area_km2": data.grid_summary.flooded_area_km2 if data.grid_summary else 0.0,
            "active_flood_pps_count": data.shelters.active_flood_pps_count,
            "total_flood_victims": data.shelters.total_flood_victims,
            "shelters": nearest_pps,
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
