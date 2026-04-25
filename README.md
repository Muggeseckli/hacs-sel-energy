# SEL Energy — Home Assistant Integration

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)

Home Assistant custom integration for **SEL (Smart Energy Link)** energy communities ([portal.sel.energy](https://portal.sel.energy)).

SEL is a Swiss energy community platform (Eigenverbrauchsgemeinschaft / EWG) that allows residents to share solar energy and track their consumption. This integration imports electricity, heat, and water data into Home Assistant's Energy Dashboard — including full historical data from the current year.

---

## Features

- **Full history import** on first setup (current year, month by month)
- **Automatic 15-minute updates** for current data
- **Grid vs. Solar split** — separate tracking for grid electricity and community solar
- **Cost statistics** — accumulated CHF costs injected directly into HA recorder
- **Adjustable tariffs** — two number entities to set your grid and solar tariffs
- **Energy Dashboard ready** — all statistics compatible with HA's Energy Dashboard

### Entities created

| Entity | Type | Description |
|--------|------|-------------|
| SEL Autarchy | Sensor | Current autarchy rate in % |
| SEL Grid Electricity Today | Sensor | Grid electricity today (Wh) |
| SEL Solar Electricity Today | Sensor | Solar electricity today (Wh) |
| SEL Total Electricity Today | Sensor | Total electricity today (Wh) |
| SEL Heat Today | Sensor | Heat consumption today (Wh) |
| SEL Water Today | Sensor | Water consumption today (m³) |
| SEL Grid Tariff | Number | Grid electricity tariff (CHF/kWh) |
| SEL Solar Tariff | Number | Solar electricity tariff (CHF/kWh) |

### Statistics injected into Energy Dashboard

| Statistic ID | Unit | Description |
|---|---|---|
| `sel_energy:electricity_grid_kwh` | kWh | Cumulative grid electricity |
| `sel_energy:electricity_solar_kwh` | kWh | Cumulative solar electricity |
| `sel_energy:heat_kwh` | kWh | Cumulative heat |
| `sel_energy:water_m3` | m³ | Cumulative water |
| `sel_energy:electricity_grid_cost_chf` | CHF | Cumulative grid electricity cost |
| `sel_energy:electricity_solar_cost_chf` | CHF | Cumulative solar electricity cost |

---

## Requirements

- Home Assistant 2024.1 or newer
- An active account on [portal.sel.energy](https://portal.sel.energy)
- Your SEL **Community ID** (visible in the portal URL, e.g. `community=98`)

---

## Installation

### Via HACS (recommended)

1. Open HACS → Integrations → ⋮ → Custom repositories
2. Add `https://github.com/janiksteiner/hacs-sel-energy` as **Integration**
3. Search for "SEL Energy" and install
4. Restart Home Assistant

### Manual

1. Download this repository
2. Copy the `custom_components/sel_energy` folder into your HA `config/custom_components/` directory
3. Restart Home Assistant

---

## Configuration

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for **SEL Energy**
3. Enter your portal e-mail, password and Community ID
4. Click **Submit**

The integration will immediately start importing history in the background. This may take 10–20 seconds for a full year of data.

---

## Energy Dashboard setup

After setup, go to **Settings → Energy** and add:

**Electricity grid → Add consumption:**
- `sel_energy:electricity_grid_kwh` — cost: `sel_energy:electricity_grid_cost_chf`
- `sel_energy:electricity_solar_kwh` — cost: `sel_energy:electricity_solar_cost_chf`

**Heat:**
- `sel_energy:heat_kwh`

**Water:**
- `sel_energy:water_m3`

---

## Adjusting tariffs

The default tariffs are placeholders. Set your actual tariffs:

1. Go to **Settings → Devices & Services → SEL Energy**
2. Open the device and find the two number entities
3. Set your current grid tariff (CHF/kWh) and solar tariff (CHF/kWh)

Tariff changes apply to future data only — historical cost statistics are not recalculated.

---

## Troubleshooting

**No data appears after setup**
- Check that your Community ID is correct (visible in the portal URL)
- Check Home Assistant logs for `sel_energy` errors

**Negative values in Energy Dashboard**
- This can occur when individual device statistics and SEL grid data use different time buckets. It is a display artifact and does not affect monthly totals.

---

## Contributing

Issues and pull requests are welcome at [github.com/janiksteiner/hacs-sel-energy](https://github.com/janiksteiner/hacs-sel-energy).

---

## License

MIT
