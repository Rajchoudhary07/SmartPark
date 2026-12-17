"""OpenCV preprocessing and Tesseract OCR pipeline for vehicle license plates."""

from __future__ import annotations

import re
from typing import Iterable

import cv2
import numpy as np
import pytesseract
from PIL import Image

PLATE_PATTERN = re.compile(r"^[A-Z]{2}\d{1,2}[A-Z]{1,3}\d{3,4}$")


def normalize_plate(text: str | None) -> str:
    """Normalize plate strings to uppercase alphanumeric tokens up to 16 chars."""
    if not text:
        return ""
    cleaned = re.sub(r"[^A-Z0-9]", "", str(text).upper())
    return cleaned[:16]


def is_valid_indian_plate(plate: str) -> bool:
    """Return True when normalized text matches standard Indian registration format."""
    return bool(PLATE_PATTERN.match(normalize_plate(plate)))


def preprocess_plate_candidates(image: Image.Image) -> list[np.ndarray]:
    """Generate grayscale threshold variants to improve OCR resilience across lighting."""
    rgb = np.array(image.convert("RGB"))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    upscaled = cv2.resize(gray, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
    denoised = cv2.bilateralFilter(upscaled, 11, 17, 17)

    _, otsu = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    adaptive = cv2.adaptiveThreshold(
        denoised,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11,
    )
    return [otsu, adaptive]


def _pick_best_candidate(candidates: Iterable[str]) -> str:
    normalized = [normalize_plate(c) for c in candidates if normalize_plate(c)]
    for candidate in normalized:
        if is_valid_indian_plate(candidate):
            return candidate
    return max(normalized, key=len, default="")


def read_plate(image: Image.Image, tesseract_cmd: str | None = None) -> str:
    """Run multi-pass OCR over preprocessed plate image variants with safe fallback."""
    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    raw_reads: list[str] = []
    try:
        for variant in preprocess_plate_candidates(image):
            text = pytesseract.image_to_string(
                variant,
                config="--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
            )
            raw_reads.append(text)
    except Exception:
        return ""
    return _pick_best_candidate(raw_reads)
