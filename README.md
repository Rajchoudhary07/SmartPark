# SmartPark

Real-time Automated Number Plate Recognition (ANPR), parking fee calculation, and exit-barrier control prototype built with Python, OpenCV, Tesseract OCR, SQLite, and Streamlit.

## Features
- **Number Plate Preprocessing & OCR (`read_plate`):** Grayscale conversion, cubic upscaling, bilateral filtering, Otsu thresholding, and Tesseract whitelist OCR with plate normalization.
- **Persistent Vehicle & Session Audit (`SQLite`):** Tracks registered vehicles, autopay status, entry/exit timestamps, parking duration, and barrier release state.
- **Interactive Dashboard (`Streamlit`):** Supports camera capture, manual OCR fallback, autopay/payment simulation, and session history logs.

## Run Locally
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```
*(Requires Tesseract OCR installed on your system, e.g., `brew install tesseract` on macOS.)*
