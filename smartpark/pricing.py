"""Parking fee calculation and receipt breakdown utilities."""

from __future__ import annotations

from dataclasses import dataclass

from .config import Settings


@dataclass(frozen=True)
class FeeBreakdown:
    """Calculated parking tariff summary."""

    vehicle_type: str
    duration_hours: float
    hourly_rate: float
    amount_due: float


def calculate_fee(
    duration_hours: float,
    vehicle_type: str = "Car",
    settings: Settings | None = None,
) -> FeeBreakdown:
    """Compute parking fee using configured vehicle tariffs and minimum duration."""
    cfg = settings or Settings()
    hours = float(duration_hours)
    if hours <= 0:
        raise ValueError("duration_hours must be greater than zero")
    if hours > cfg.max_billable_hours:
        raise ValueError(f"duration_hours cannot exceed {cfg.max_billable_hours}")

    billable_hours = max(cfg.min_billable_hours, hours)
    rate = cfg.rate_for(vehicle_type)
    amount = round(billable_hours * rate, 2)
    return FeeBreakdown(
        vehicle_type=vehicle_type if vehicle_type in cfg.hourly_rates else "Car",
        duration_hours=round(billable_hours, 2),
        hourly_rate=rate,
        amount_due=amount,
    )
