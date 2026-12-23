# Urban Solar Energy for Home Assistant

**Unofficial HACS integration to track surplus injection and its valuation from Urban Solar Energy.**

[![Unit Tests](https://github.com/Ducatel/UrbanSolarEnergyHomeAssistant/actions/workflows/tests.yml/badge.svg)](https://github.com/Ducatel/UrbanSolarEnergyHomeAssistant/actions/workflows/tests.yml)
[![codecov](https://codecov.io/github/Ducatel/UrbanSolarEnergyHomeAssistant/graph/badge.svg?token=KQ6SPT69M0)](https://codecov.io/github/Ducatel/UrbanSolarEnergyHomeAssistant)

---

## Features

This integration allows you to monitor your photovoltaic production and resale data from **Urban Solar Energy** directly in Home Assistant. It provides the following sensors:

- **Total Production** (kWh) – Cumulative energy production.
- **Current Wallet** (€) – Balance calculated from unbilled volumes (matches Urban Solar portal).
- **Estimated Total Value** (€) – Estimated value of all production based on historical prices.
- **Monthly Production** (kWh) – Production for the current month, with a `monthly` attribute containing detailed history per month.
- **Current Purchase Price** (€/kWh) – Current buyback rate for your surplus energy.
- **Last Update** – Last successful refresh, with `consecutive_failures` and `last_update_success` attributes for monitoring.
- **Force Update** button – Requests a refresh immediately without waiting for the next scheduled interval.

**Data is automatically refreshed every 24 hours by default. The interval is configurable from 1 to 168 hours.**

---

## Installation

### Option 1: Using HACS (Recommended)

1. In Home Assistant, go to **HACS > Integrations > + (Add) > Custom repositories**.
2. Add the repository URL as a **Custom Repository** of type **Integration**.
3. Search for and install **Urban Solar** from HACS.
4. Restart Home Assistant.
5. Go to **Settings > Devices & Services > Add Integration** and select **Urban Solar**.
6. Enter your **email**, **password**, and **PDL (Point of Delivery)** when prompted.

### Option 2: Manual Installation

1. Copy the `custom_components/urban_solar_energy/` folder into your Home Assistant's `custom_components/` directory.
2. Restart Home Assistant.
3. Go to **Settings > Devices & Services > Add Integration** and select **Urban Solar**.
4. Enter your credentials (email, password, PDL).

---

## Configuration

The integration requires the following information during setup:

| Field       | Description                                                                 | Example           |
|-------------|-----------------------------------------------------------------------------|-------------------|
| **Email**   | Your Urban Solar Energy account email.                                     | `user@example.com` |
| **Password**| Your Urban Solar Energy account password.                                  | `••••••••`         |
| **PDL**     | Your **Point of Delivery** (PDL) identifier (found in your Urban Solar account or bills). | `0123456789` |

> **⚠️ Security Note:**
> - Credentials are **stored** in Home Assistant's configuration entries.
> - They are **never logged** or exposed in the integration's code.
> - They are **only used** to authenticate with the Urban Solar API.

---

## Entities

Once configured, the integration creates the following entities in Home Assistant:

### Sensors

| Entity ID (Example) | Name | Unit | Description |
|--------------------|------|------|-------------|
| `sensor.urban_solar_<pdl>_total_production` | Total Production | kWh | Total energy produced (all-time). |
| `sensor.urban_solar_<pdl>_wallet` | Current Wallet | € | Balance from unbilled volumes (matches Urban Solar portal). |
| `sensor.urban_solar_<pdl>_estimated_value` | Estimated Total Value | € | Estimated value of all production. |
| `sensor.urban_solar_<pdl>_current_month_production` | Monthly Production | kWh | Production for the current month. |
| `sensor.urban_solar_<pdl>_current_price` | Current Purchase Price | €/kWh | Current buyback rate. |
| `sensor.urban_solar_<pdl>_derniere_mise_a_jour` | Last Update | timestamp | Last successful refresh and retrieval health. |

### Button

| Entity ID (Example) | Name | Description |
|--------------------|------|-------------|
| `button.urban_solar_<pdl>_forcer_la_mise_a_jour` | Force Update | Forces an immediate data refresh. |

### Attributes

The **Monthly Production** sensor (`current_month_production`) includes the following attributes:

| Attribute | Description | Example |
|-----------|-------------|---------|
| `month` | Current month in `YYYY-MM` format. | `"2026-08"` |
| `monthly` | List of monthly production/value data. | See below |
| `last_updated` | Timestamp of the last data update. | `"2026-08-10T12:00:00+00:00"` |

**Example `monthly` attribute:**
```json
[
  {
    "month": "2025-01",
    "production_kwh": 300.5,
    "price_eur_per_kwh": 0.065,
    "value_eur": 19.53
  },
  {
    "month": "2025-02",
    "production_kwh": 280.0,
    "price_eur_per_kwh": 0.067,
    "value_eur": 18.76
  }
]
```

The **Last Update** sensor exposes:

| Attribute | Description |
|-----------|-------------|
| `consecutive_failures` | Number of consecutive failed refreshes. |
| `last_update_success` | Whether the latest refresh succeeded. |

---

## Data Refresh

- **Default Interval:** 24 hours.
- **Configuration:** Open **Settings > Devices & Services > Urban Solar > Configure** and set **Refresh interval (hours)** from 1 to 168. Saving the option reloads the integration.
- **Manual Refresh:** Press the **Force Update** button on the Urban Solar device, or call `button.press` on its entity.

### Status card example

See [`sample/card-status.yaml`](sample/card-status.yaml) for a Lovelace markdown card that displays the last successful refresh and warns when consecutive failures occur. Replace `VOTRE_PDL` with your PDL in the example entity ID.

> **Note:** Frequent refreshes may be rate-limited by the Urban Solar API. Use the default interval unless necessary.

---

## Troubleshooting

### Common Issues

| Issue | Solution |
|-------|----------|
| **"Invalid credentials" error** | Verify your email, password, and PDL. Reset your password if needed. |
| **"Cannot connect" error** | Check your internet connection. The Urban Solar API may be temporarily unavailable. |
| **No sensors appear** | Ensure the integration setup completed successfully. Check Home Assistant logs for errors. |
| **Data not updating** | Press **Force Update**, or wait for the next configured refresh cycle. Check the **Last Update** sensor and Home Assistant logs. |

### Enable Debug Logging

To diagnose issues, enable debug logging for the integration:

1. Go to **Settings > System > Logging**.
2. Add the following configuration:
   ```yaml
   logger:
     default: info
     logs:
       custom_components.urban_solar_energy: debug
   ```
3. Restart Home Assistant and check the logs for detailed error messages.

---

## Limitations

1. **Historical Data:** The Urban Solar API only provides data starting from **January 1, 2025**. Earlier data will not be included.
2. **Wallet vs. Estimated Value:**
   - The **wallet** (`wallet_eur`) is calculated by Urban Solar and includes only **unbilled volumes**.
   - The **estimated value** (`estimated_value`) is calculated locally from all production data and may differ slightly.
3. **Multi-PDL Support:** Currently, only one PDL per configuration entry is supported. For multiple PDLs, create separate entries.

---

## Development

### Docker Compose

A Home Assistant container can be started with the custom component bind-mounted directly from this repository:

```bash
cp .env.example .env
docker compose up -d
```

Open **http://localhost:8123** (or the port set in `HA_PORT`), complete the Home Assistant onboarding if asked, then add **Urban Solar** under **Settings > Devices & Services > Add Integration** with your Urban Solar credentials and PDL.

The persistent configuration is stored in `ha-config/` by default. You can change `HA_CONFIG_PATH` in `.env` to reuse another test configuration. Both `.env` and `ha-config/` are ignored by Git. After changing the integration code, reload the integration or restart the container.

Stop the container with:

```bash
docker compose down
```

The `ha-config/` directory is preserved when the container is stopped.

### Dev Container

This project includes a **Dev Container** configuration for VS Code:
- **Base Image:** `mcr.microsoft.com/devcontainers/python:3.14`
- **Extensions:** Python, Pylance, Debugpy
- **Forwarded Port:** 8123 (Home Assistant)


### Running Tests

The project includes a **comprehensive unit test suite** (114 tests) to validate the integration functionality.

1. **Install test dependencies:**
   ```bash
   pip install -r requirements_test.txt
   ```

2. **Run all tests:**
   ```bash
   pytest
   ```

3. **Run with code coverage:**
   ```bash
   pytest --cov=custom_components/urban_solar_energy --cov-report=term-missing
   ```

4. **Run specific tests:**
   ```bash
   # Specific module
   pytest tests/test_api.py
   
   # Specific class
   pytest tests/test_api.py::TestUrbanSolarClientInitialization
   
   # Specific test
   pytest tests/test_api.py::TestUrbanSolarClientInitialization::test_init_creates_unique_session_id
   ```

#### Test Coverage

- **API Client:** Initialization, headers, price calculation, data aggregation, error handling
- **Coordinator:** Initialization, data updates, error handling, properties
- **Sensors:** Descriptions, initialization, native values, extra attributes, inheritance
- **Integration:** Setup, unload, platform forwarding

---

## Contributing

1. **Fork** this repository.
2. **Create a branch** for your changes.
3. **Test** your changes locally using the test suite.
4. **Submit a pull request** with a clear description of your changes.

> **Note:** All pull requests should pass the existing tests. Add new tests for any new functionality.

---

## License

This integration is **unofficial** and not affiliated with Urban Solar Energy. It is provided as-is for personal use.

---


## Proudly built with Mistral AI Vibe 🧡

This project was **proudly developed with the help of
[Mistral AI Vibe](https://mistral.ai)** the coding agent did the heavy lifting while the human
steered the ship.

If you enjoy this project and would like to **sponsor its journey**, the author would
be absolutely delighted! Your support keeps the commits coming and the adventures
going. 💛

## Support

- **Issues:** [GitHub Issues](https://github.com/Ducatel/UrbanSolarEnergyHomeAssistant/issues)
- **Discussions:** [GitHub Discussions](https://github.com/Ducatel/UrbanSolarEnergyHomeAssistant/discussions)
- **Home Assistant Community:** [Forum](https://community.home-assistant.io/)
