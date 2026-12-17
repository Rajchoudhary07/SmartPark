from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image, ImageDraw

from smartpark import (
    ParkingRepository,
    Settings,
    calculate_fee,
    is_valid_indian_plate,
    load_settings,
    normalize_plate,
    read_plate,
)
from smartpark.ocr import _pick_best_candidate, preprocess_plate_candidates


def test_normalize_and_validate_indian_plate():
    assert normalize_plate(" cg-07 ab 1234 ") == "CG07AB1234"
    assert normalize_plate("mh 12!!xy-7788") == "MH12XY7788"
    assert is_valid_indian_plate("CG07AB1234") is True
    assert is_valid_indian_plate("DL01PQ4567") is True
    assert is_valid_indian_plate("INVALID") is False


def test_preprocess_candidates_returns_binary_images():
    img = Image.new("RGB", (240, 80), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((20, 25), "CG07AB1234", fill=(0, 0, 0))
    variants = preprocess_plate_candidates(img)
    assert len(variants) == 2
    for variant in variants:
        assert variant.shape == (160, 480)


def test_read_plate_prefers_valid_pattern_and_handles_errors():
    assert _pick_best_candidate(["NOISE1", "cg-07 ab 1234"]) == "CG07AB1234"
    img = Image.new("RGB", (100, 40), color=(255, 255, 255))
    with patch("smartpark.ocr.pytesseract.image_to_string", side_effect=["XX", "MH12XY7788"]):
        assert read_plate(img) == "MH12XY7788"
    with patch("smartpark.ocr.pytesseract.image_to_string", side_effect=RuntimeError("tesseract missing")):
        assert read_plate(img) == ""


def test_calculate_fee_by_vehicle_type_and_bounds():
    car_fee = calculate_fee(2.5, "Car")
    assert car_fee.hourly_rate == 20.0
    assert car_fee.amount_due == 50.0

    suv_fee = calculate_fee(2.0, "SUV")
    assert suv_fee.hourly_rate == 30.0
    assert suv_fee.amount_due == 60.0

    min_fee = calculate_fee(0.2, "Motorcycle")
    assert min_fee.duration_hours == 0.5
    assert min_fee.amount_due == 5.0

    with pytest.raises(ValueError):
        calculate_fee(0, "Car")
    with pytest.raises(ValueError):
        calculate_fee(100, "Car")


def test_repository_crud_revenue_and_csv(tmp_path: Path):
    db_file = tmp_path / "test_smartpark.db"
    repo = ParkingRepository(str(db_file))
    repo.seed_demo_data()

    seeded = repo.get_vehicle("cg-07 ab 1234")
    assert seeded is not None
    assert seeded.owner == "Aarav Sharma"

    saved = repo.save_vehicle("ka01ab9999", "  Neha Verma ", "Van", True)
    assert saved.plate == "KA01AB9999"
    assert repo.get_vehicle("KA01AB9999").autopay is True

    repo.add_session("KA01AB9999", 2.0, 70.0, "Paid", "Opened")
    repo.add_session("MH12XY7788", 1.0, 20.0, "Unpaid", "Closed")

    assert len(repo.list_sessions()) == 2
    assert repo.total_paid_revenue() == 70.0
    csv_text = repo.export_sessions_csv()
    assert "KA01AB9999" in csv_text
    assert "DurationHours" in csv_text


def test_load_settings_from_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("SMARTPARK_DB_PATH", "/tmp/custom.db")
    monkeypatch.setenv("SMARTPARK_RATE_SUV", "45")
    cfg = load_settings()
    assert isinstance(cfg, Settings)
    assert cfg.db_path == "/tmp/custom.db"
    assert cfg.rate_for("SUV") == 45.0
