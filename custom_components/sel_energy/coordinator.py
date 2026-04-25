from __future__ import annotations

import logging
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import aiohttp

from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.models import StatisticData, StatisticMetaData
from homeassistant.components.recorder.statistics import (
    StatisticMeanType,
    async_add_external_statistics,
    get_last_statistics,
    statistics_during_period,
)
from homeassistant.const import UnitOfEnergy, UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    API_BASE, CONF_ACCESS_TOKEN, CONF_REFRESH_TOKEN, DOMAIN, UPDATE_INTERVAL_MINUTES,
    TARIFF_GRID_CHF_KWH, TARIFF_SOLAR_CHF_KWH,
)

_LOGGER = logging.getLogger(__name__)

STAT_ELEC_GRID = f"{DOMAIN}:electricity_grid_kwh"
STAT_ELEC_SOLAR = f"{DOMAIN}:electricity_solar_kwh"
STAT_HEAT = f"{DOMAIN}:heat_kwh"
STAT_WATER = f"{DOMAIN}:water_m3"
STAT_COST_GRID = f"{DOMAIN}:electricity_grid_cost_chf"
STAT_COST_SOLAR = f"{DOMAIN}:electricity_solar_cost_chf"

STAT_META = {
    STAT_ELEC_GRID: ("SEL Grid Electricity", UnitOfEnergy.KILO_WATT_HOUR, "energy"),
    STAT_ELEC_SOLAR: ("SEL Solar Electricity", UnitOfEnergy.KILO_WATT_HOUR, "energy"),
    STAT_HEAT: ("SEL Heat", UnitOfEnergy.KILO_WATT_HOUR, "energy"),
    STAT_WATER: ("SEL Water", UnitOfVolume.CUBIC_METERS, "volume"),
    STAT_COST_GRID: ("SEL Grid Electricity Cost", "CHF", None),
    STAT_COST_SOLAR: ("SEL Solar Electricity Cost", "CHF", None),
}


class SELDataUpdateCoordinator(DataUpdateCoordinator):
    def __init__(self, hass: HomeAssistant, entry) -> None:
        self.entry = entry
        self.access_token: str = entry.data.get(CONF_ACCESS_TOKEN, "")
        self.refresh_token: str = entry.data.get(CONF_REFRESH_TOKEN, "")
        self.tariff_grid: float = TARIFF_GRID_CHF_KWH
        self.tariff_solar: float = TARIFF_SOLAR_CHF_KWH
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=UPDATE_INTERVAL_MINUTES),
        )

    # -------------------------------------------------------------------------
    # Token management
    # -------------------------------------------------------------------------

    async def _async_ensure_token(self, session: aiohttp.ClientSession) -> None:
        try:
            async with session.post(
                f"{API_BASE}/auth/refresh/",
                json={"refresh": self.refresh_token},
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    self._store_tokens(data["access"], data["refresh"])
                    return
        except Exception:
            pass

        async with session.post(
            f"{API_BASE}/auth/login/",
            json={"email": self.entry.data["email"], "password": self.entry.data["password"]},
        ) as resp:
            if resp.status != 200:
                raise UpdateFailed(f"Login failed: HTTP {resp.status}")
            data = await resp.json()
            self._store_tokens(data["access"], data["refresh"])

    def _store_tokens(self, access: str, refresh: str) -> None:
        self.access_token = access
        self.refresh_token = refresh
        self.hass.config_entries.async_update_entry(
            self.entry,
            data={**self.entry.data, CONF_ACCESS_TOKEN: access, CONF_REFRESH_TOKEN: refresh},
        )

    # -------------------------------------------------------------------------
    # API fetching
    # -------------------------------------------------------------------------

    async def _fetch(self, session: aiohttp.ClientSession, endpoint: str, from_str: str, to_str: str) -> list:
        community_id = self.entry.data["community_id"]
        url = f"{API_BASE}/sel/{endpoint}/?from={from_str}&to={to_str}&ts_format=ms&community={community_id}"
        async with session.get(url, headers={"Authorization": f"Bearer {self.access_token}"}) as resp:
            if resp.status != 200:
                _LOGGER.warning("SEL API %s returned HTTP %s", url, resp.status)
                return []
            data = await resp.json()
            return data.get("data", [])

    # -------------------------------------------------------------------------
    # Statistics helpers
    # -------------------------------------------------------------------------

    @staticmethod
    def _to_hourly(points: list, value_key: str) -> dict[datetime, float]:
        hourly: dict[datetime, float] = defaultdict(float)
        for p in points:
            ts = datetime.fromtimestamp(p["timestamp"] / 1000, tz=timezone.utc)
            hour = ts.replace(minute=0, second=0, microsecond=0)
            hourly[hour] += p.get(value_key, 0.0)
        return hourly

    @staticmethod
    def _build_stats(hourly: dict, baseline: float, divisor: float = 1000.0) -> list[StatisticData]:
        result = []
        cumulative = baseline
        for hour in sorted(hourly):
            cumulative += hourly[hour] / divisor
            result.append(StatisticData(start=hour, sum=round(cumulative, 4)))
        return result

    @staticmethod
    def _build_cost_stats(hourly_wh: dict, baseline: float, tariff: float) -> list[StatisticData]:
        result = []
        cumulative = baseline
        for hour in sorted(hourly_wh):
            cumulative += hourly_wh[hour] / 1000.0 * tariff
            result.append(StatisticData(start=hour, sum=round(cumulative, 4)))
        return result

    async def _get_last_sum(self, statistic_id: str, before: datetime) -> float:
        """Return the last cumulative sum recorded strictly before `before`."""
        data = await get_instance(self.hass).async_add_executor_job(
            statistics_during_period,
            self.hass,
            before - timedelta(days=32),
            before,
            {statistic_id},
            "hour",
            None,
            {"sum"},
        )
        if data and statistic_id in data and data[statistic_id]:
            return float(data[statistic_id][-1].get("sum") or 0.0)
        return 0.0

    def _inject(self, statistic_id: str, stats: list[StatisticData]) -> None:
        if not stats:
            return
        name, unit, unit_class = STAT_META[statistic_id]
        kwargs: dict = dict(
            mean_type=StatisticMeanType.NONE,
            has_sum=True,
            name=name,
            source=DOMAIN,
            statistic_id=statistic_id,
            unit_of_measurement=unit,
        )
        if unit_class is not None:
            kwargs["unit_class"] = unit_class
        async_add_external_statistics(self.hass, StatisticMetaData(**kwargs), stats)

    # -------------------------------------------------------------------------
    # One-time history import
    # -------------------------------------------------------------------------

    async def async_import_history(self) -> None:
        """Import full history into HA statistics. Runs once after setup; subsequent calls are incremental."""
        _LOGGER.info("SEL: Starting history import")
        now = datetime.now(tz=timezone.utc)

        jan1 = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        start = jan1

        for stat_id in (STAT_ELEC_GRID, STAT_COST_GRID):
            last = await get_instance(self.hass).async_add_executor_job(
                get_last_statistics, self.hass, 1, stat_id, True, {"sum"}
            )
            if last and stat_id in last and last[stat_id]:
                candidate = datetime.fromtimestamp(last[stat_id][0]["start"], tz=timezone.utc)
                if candidate < start:
                    start = candidate
            else:
                start = jan1
                break

        if start == jan1:
            _LOGGER.info("SEL: First import starting from %s", start.date())
        else:
            _LOGGER.info("SEL: Incremental import from %s", start.date())

        all_elec, all_heat, all_water = [], [], []

        async with aiohttp.ClientSession() as session:
            await self._async_ensure_token(session)
            cursor = start
            while cursor < now:
                month_end = min((cursor + timedelta(days=32)).replace(day=1), now)
                from_str = cursor.strftime("%Y-%m-%d")
                to_str = month_end.strftime("%Y-%m-%d")
                _LOGGER.debug("SEL: Fetching %s → %s", from_str, to_str)
                all_elec.extend(await self._fetch(session, "member-autarchy-electricity", from_str, to_str))
                all_heat.extend(await self._fetch(session, "member-consumption-heat", from_str, to_str))
                all_water.extend(await self._fetch(session, "member-consumption-water", from_str, to_str))
                cursor = month_end

        grid_h = self._to_hourly(
            [{"timestamp": d["timestamp"], "wattHours": max(0.0, d["wattHours"] - d.get("ownConsumption", 0.0))} for d in all_elec],
            "wattHours",
        )
        solar_h = self._to_hourly(
            [{"timestamp": d["timestamp"], "wattHours": d.get("ownConsumption", 0.0)} for d in all_elec],
            "wattHours",
        )
        heat_h = self._to_hourly(all_heat, "wattHours")
        water_h = self._to_hourly(all_water, "cubicmeter")

        self._inject(STAT_ELEC_GRID, self._build_stats(grid_h, 0.0))
        self._inject(STAT_ELEC_SOLAR, self._build_stats(solar_h, 0.0))
        self._inject(STAT_HEAT, self._build_stats(heat_h, 0.0))
        self._inject(STAT_WATER, self._build_stats(water_h, 0.0, divisor=1.0))
        self._inject(STAT_COST_GRID, self._build_cost_stats(grid_h, 0.0, self.tariff_grid))
        self._inject(STAT_COST_SOLAR, self._build_cost_stats(solar_h, 0.0, self.tariff_solar))

        _LOGGER.info("SEL: History import complete (%d electricity, %d heat, %d water points)", len(all_elec), len(all_heat), len(all_water))

    # -------------------------------------------------------------------------
    # Regular 15-min update
    # -------------------------------------------------------------------------

    async def _async_update_data(self) -> dict:
        now = datetime.now(tz=timezone.utc)
        community_id = self.entry.data["community_id"]

        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        from_str = month_start.strftime("%Y-%m-%d")
        to_str = (now + timedelta(days=1)).strftime("%Y-%m-%d")

        async with aiohttp.ClientSession() as session:
            await self._async_ensure_token(session)
            headers = {"Authorization": f"Bearer {self.access_token}"}
            try:
                async with session.get(
                    f"{API_BASE}/energy/status/?community={community_id}", headers=headers
                ) as resp:
                    status = await resp.json()

                elec = await self._fetch(session, "member-autarchy-electricity", from_str, to_str)
                heat = await self._fetch(session, "member-consumption-heat", from_str, to_str)
                water = await self._fetch(session, "member-consumption-water", from_str, to_str)

            except aiohttp.ClientError as err:
                raise UpdateFailed(f"API error: {err}") from err

        grid_base = await self._get_last_sum(STAT_ELEC_GRID, month_start)
        solar_base = await self._get_last_sum(STAT_ELEC_SOLAR, month_start)
        heat_base = await self._get_last_sum(STAT_HEAT, month_start)
        water_base = await self._get_last_sum(STAT_WATER, month_start)
        cost_grid_base = await self._get_last_sum(STAT_COST_GRID, month_start)
        cost_solar_base = await self._get_last_sum(STAT_COST_SOLAR, month_start)

        grid_h = self._to_hourly(
            [{"timestamp": d["timestamp"], "wattHours": max(0.0, d["wattHours"] - d.get("ownConsumption", 0.0))} for d in elec],
            "wattHours",
        )
        solar_h = self._to_hourly(
            [{"timestamp": d["timestamp"], "wattHours": d.get("ownConsumption", 0.0)} for d in elec],
            "wattHours",
        )
        heat_h = self._to_hourly(heat, "wattHours")
        water_h = self._to_hourly(water, "cubicmeter")

        self._inject(STAT_ELEC_GRID, self._build_stats(grid_h, grid_base))
        self._inject(STAT_ELEC_SOLAR, self._build_stats(solar_h, solar_base))
        self._inject(STAT_HEAT, self._build_stats(heat_h, heat_base))
        self._inject(STAT_WATER, self._build_stats(water_h, water_base, divisor=1.0))
        self._inject(STAT_COST_GRID, self._build_cost_stats(grid_h, cost_grid_base, self.tariff_grid))
        self._inject(STAT_COST_SOLAR, self._build_cost_stats(solar_h, cost_solar_base, self.tariff_solar))

        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        midnight_ms = int(midnight.timestamp() * 1000)

        elec_today = [d for d in elec if d["timestamp"] >= midnight_ms]
        heat_today = [d for d in heat if d["timestamp"] >= midnight_ms]
        water_today = [d for d in water if d["timestamp"] >= midnight_ms]

        return {
            "autarchy": status.get("autarchy"),
            "electricity_grid_wh": sum(max(0.0, d["wattHours"] - d.get("ownConsumption", 0.0)) for d in elec_today),
            "electricity_solar_wh": sum(d.get("ownConsumption", 0.0) for d in elec_today),
            "electricity_total_wh": sum(d["wattHours"] for d in elec_today),
            "heat_wh": sum(d["wattHours"] for d in heat_today),
            "water_m3": sum(d.get("cubicmeter", 0.0) for d in water_today),
            "midnight": midnight.isoformat(),
        }
