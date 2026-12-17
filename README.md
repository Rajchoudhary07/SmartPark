# SmartPark — ANPR Parking Identification & Automated Exit Control

[![CI](https://github.com/Rajchoudhary07/SmartPark/actions/workflows/ci.yml/badge.svg)](https://github.com/Rajchoudhary07/SmartPark/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

Modular Automated Number Plate Recognition (ANPR), vehicle-category tariff calculation, SQLite audit persistence, and exit-barrier control system built with **Python**, **OpenCV**, **Tesseract OCR**, **SQLite**, and **Streamlit**.

---

## Architecture

```
SmartPark/
├── app.py                   # Streamlit operator console (upload/camera OCR, barrier flow, CSV export)
├── smartpark/
│   ├── config.py            # Environment-driven Settings & per-vehicle hourly rates
│   ├── ocr.py               # OpenCV multi-pass preprocessing (Otsu + adaptive) & Tesseract OCR
│   ├── pricing.py           # Duration bounds & vehicle-type tariff calculator
│   └── db.py                # Context-managed SQLite ParkingRepository & CSV export
├── tests/
│   └── test_smartpark.py    # Unit & persistence test suite (pytest)
├── Dockerfile               # Containerized Streamlit + Tesseract runtime
└── .github/workflows/ci.yml # Automated multi-Python CI matrix (3.11, 3.12, 3.13)
```

---

## Key Capabilities

- **Multi-Pass ANPR (`smartpark/ocr.py`):** Converts captures to grayscale, applies cubic upscaling and bilateral denoising, evaluates both Otsu and adaptive Gaussian threshold candidates with Tesseract whitelist OCR, and validates against Indian plate formats (`XX00XX0000`).
- **Dynamic Tariffs (`smartpark/pricing.py`):** Configurable hourly rates by vehicle class (`Motorcycle`, `Car`, `SUV`, `Van`) with minimum half-hour billing and strict duration bounds.
- **Persistent Audit Ledger (`smartpark/db.py`):** Context-managed SQLite storage (`vehicles` & `sessions`), live revenue summary, and one-click CSV session export.
- **Environment Configuration (`smartpark/config.py`):** Override DB path, currency symbol, Tesseract binary path, and tariffs via `.env` / environment variables (see `.env.example`).

---

## Local Setup

> Requires **Python 3.11+** and system **Tesseract OCR** (`brew install tesseract` on macOS, `sudo apt install tesseract-ocr` on Ubuntu/Debian).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

### Run Tests

```bash
pip install pytest
pytest -v
```

### Run with Docker

```bash
docker build -t smartpark .
docker run -p 8501:8501 smartpark
```
