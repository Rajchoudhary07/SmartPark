"""SmartPark core package for ANPR preprocessing, tariff calculation, and SQLite persistence."""

from .config import Settings, load_settings
from .db import ParkingRepository
from .ocr import is_valid_indian_plate, normalize_plate, read_plate
from .pricing import FeeBreakdown, calculate_fee

__all__ = [
    "FeeBreakdown",
    "ParkingRepository",
    "Settings",
    "calculate_fee",
    "is_valid_indian_plate",
    "load_settings",
    "normalize_plate",
    "read_plate",
]
