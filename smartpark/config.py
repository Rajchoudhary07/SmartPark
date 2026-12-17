"""Environment-backed configuration and tariff tables for SmartPark."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


DEFAULT_RATES: dict[str, float] = {
    "Motorcycle": 10.0,
    "Car": 20.0,
    "SUV": 30.0,
    "Van": 35.0,
}


@dataclass(frozen=True)
class Settings:
    """Application settings resolved from environment variables."""

    db_path: str = "smartpark.db"
    currency_symbol: str = "₹"
    min_billable_hours: float = 0.5
    max_billable_hours: float = 72.0
    hourly_rates: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_RATES))
    tesseract_cmd: str | None = None

    def rate_for(self, vehicle_type: str) -> float:
        return self.hourly_rates.get(vehicle_type, self.hourly_rates["Car"])


def load_settings() -> Settings:
    """Load SmartPark settings from environment variables with safe defaults."""
    rates = dict(DEFAULT_RATES)
    for key, env_name in (
        ("Motorcycle", "SMARTPARK_RATE_MOTORCYCLE"),
        ("Car", "SMARTPARK_RATE_CAR"),
        ("SUV", "SMARTPARK_RATE_SUV"),
        ("Van", "SMARTPARK_RATE_VAN"),
    ):
        raw = os.environ.get(env_name)
        if raw:
            try:
                parsed = float(raw)
                if parsed > 0:
                    rates[key] = parsed
            except ValueError:
                pass

    return Settings(
        db_path=os.environ.get("SMARTPARK_DB_PATH", "smartpark.db"),
        currency_symbol=os.environ.get("SMARTPARK_CURRENCY", "₹"),
        hourly_rates=rates,
        tesseract_cmd=os.environ.get("SMARTPARK_TESSERACT_CMD") or None,
    )
