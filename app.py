import re
import sqlite3
from datetime import datetime

import cv2
import numpy as np
import pandas as pd
import pytesseract
import streamlit as st
from PIL import Image

st.set_page_config(page_title="SmartPark", page_icon="🚗", layout="wide")

DB_PATH = "smartpark.db"
RATE_PER_HOUR = 20


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """CREATE TABLE IF NOT EXISTS vehicles (
            plate TEXT PRIMARY KEY,
            owner TEXT,
            vehicle_type TEXT,
            autopay INTEGER DEFAULT 0
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plate TEXT,
            entry_time TEXT,
            exit_time TEXT,
            duration_hours REAL,
            amount REAL,
            payment_status TEXT,
            barrier_status TEXT
        )"""
    )
    conn.commit()
    return conn


def seed_demo_data():
    conn = db()
    demo = [
        ("CG07AB1234", "Aarav Sharma", "Car", 1),
        ("MH12XY7788", "Demo User 2", "Car", 0),
        ("DL01PQ4567", "Demo User 3", "SUV", 1),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO vehicles(plate, owner, vehicle_type, autopay) VALUES (?, ?, ?, ?)",
        demo,
    )
    conn.commit()
    conn.close()


def normalize_plate(text):
    text = text.upper().replace(" ", "").replace("-", "")
    text = re.sub(r"[^A-Z0-9]", "", text)
    return text[:16]


def read_plate(image):
    """Best-effort OCR. A manual plate field is provided as a reliable fallback."""
    try:
        rgb = np.array(image.convert("RGB"))
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        gray = cv2.bilateralFilter(gray, 11, 17, 17)
        _, threshold = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        raw = pytesseract.image_to_string(
            threshold,
            config="--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
        )
        return normalize_plate(raw)
    except Exception:
        return ""


def get_vehicle(plate):
    conn = db()
    row = conn.execute(
        "SELECT plate, owner, vehicle_type, autopay FROM vehicles WHERE plate = ?",
        (plate,),
    ).fetchone()
    conn.close()
    return row


def save_vehicle(plate, owner, vehicle_type, autopay):
    conn = db()
    conn.execute(
        """INSERT INTO vehicles(plate, owner, vehicle_type, autopay)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(plate) DO UPDATE SET owner=excluded.owner,
        vehicle_type=excluded.vehicle_type, autopay=excluded.autopay""",
        (plate, owner, vehicle_type, int(autopay)),
    )
    conn.commit()
    conn.close()


def add_session(plate, duration, amount, payment_status, barrier_status):
    conn = db()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """INSERT INTO sessions(plate, entry_time, exit_time, duration_hours,
        amount, payment_status, barrier_status)
        VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (plate, now, now, duration, amount, payment_status, barrier_status),
    )
    conn.commit()
    conn.close()


def get_sessions():
    conn = db()
    rows = conn.execute(
        """SELECT id, plate, entry_time, duration_hours, amount,
        payment_status, barrier_status FROM sessions ORDER BY id DESC"""
    ).fetchall()
    conn.close()
    return rows


def barrier_label():
    return "OPEN" if st.session_state.barrier_open else "CLOSED"


seed_demo_data()

if "plate" not in st.session_state:
    st.session_state.plate = "CG07AB1234"
if "owner" not in st.session_state:
    st.session_state.owner = "Aarav Sharma"
if "vehicle_type" not in st.session_state:
    st.session_state.vehicle_type = "Car"
if "autopay" not in st.session_state:
    st.session_state.autopay = True
if "duration" not in st.session_state:
    st.session_state.duration = 2
if "payment_verified" not in st.session_state:
    st.session_state.payment_verified = False
if "barrier_open" not in st.session_state:
    st.session_state.barrier_open = False
if "detected" not in st.session_state:
    st.session_state.detected = False

st.title("🚗 SmartPark")
st.caption("AI-assisted parking identification, fee calculation and automated exit control")

c1, c2, c3, c4 = st.columns(4)
rows = get_sessions()
revenue = sum(float(r[4]) for r in rows if r[5] == "Paid")
with c1:
    st.metric("Vehicles processed", len(rows))
with c2:
    st.metric("Demo revenue", f"₹{revenue:.0f}")
with c3:
    st.metric("Barrier", barrier_label())
with c4:
    st.metric("ANPR", "Ready")

st.divider()

left, right = st.columns([1, 1])

with left:
    st.subheader("1. Vehicle recognition")
    image = st.camera_input("Capture a vehicle / number plate image")
    if image is not None:
        captured = Image.open(image)
        st.image(captured, caption="Captured image", use_container_width=True)
        if st.button("🔎 Run number plate OCR", use_container_width=True):
            detected = read_plate(captured)
            if detected:
                st.session_state.plate = detected
                st.session_state.detected = True
                st.success(f"OCR result: {detected}")
            else:
                st.warning("OCR could not confidently read the plate. Use the manual demo field below.")

    manual = st.text_input(
        "Plate number for demo / OCR correction",
        value=st.session_state.plate,
        help="Use a fictional plate such as CG07AB1234 if OCR is imperfect.",
    )
    st.session_state.plate = normalize_plate(manual)

    if st.button("Load vehicle record", use_container_width=True):
        record = get_vehicle(st.session_state.plate)
        if record:
            _, owner, vehicle_type, autopay = record
            st.session_state.owner = owner
            st.session_state.vehicle_type = vehicle_type
            st.session_state.autopay = bool(autopay)
            st.session_state.detected = True
            st.success("Vehicle record found in the demo database.")
        else:
            st.session_state.detected = True
            st.info("New vehicle detected. Enter fictional demo details below.")

with right:
    st.subheader("2. Vehicle record")
    st.session_state.owner = st.text_input("Owner name", st.session_state.owner)
    st.session_state.vehicle_type = st.selectbox(
        "Vehicle type", ["Car", "SUV", "Motorcycle", "Van"],
        index=["Car", "SUV", "Motorcycle", "Van"].index(st.session_state.vehicle_type)
        if st.session_state.vehicle_type in ["Car", "SUV", "Motorcycle", "Van"] else 0,
    )
    st.session_state.autopay = st.checkbox(
        "Autopay authorization enabled", value=st.session_state.autopay
    )
    if st.button("Save vehicle record", use_container_width=True):
        if not st.session_state.plate:
            st.error("Enter a plate number first.")
        else:
            save_vehicle(
                st.session_state.plate,
                st.session_state.owner,
                st.session_state.vehicle_type,
                st.session_state.autopay,
            )
            st.success("Vehicle record saved.")

st.divider()

st.subheader("3. Parking fee and exit control")
a, b, c = st.columns(3)
with a:
    st.session_state.duration = st.number_input(
        "Parking duration (hours)", min_value=0.5, max_value=24.0,
        value=float(st.session_state.duration), step=0.5
    )
with b:
    st.metric("Rate", f"₹{RATE_PER_HOUR}/hour")
with c:
    amount = round(st.session_state.duration * RATE_PER_HOUR)
    st.metric("Amount due", f"₹{amount}")

status1, status2 = st.columns(2)
with status1:
    st.info(f"**Vehicle:** {st.session_state.plate or 'Not identified'}\n\n**Owner:** {st.session_state.owner}")
with status2:
    if st.session_state.barrier_open:
        st.success("🟢 EXIT BARRIER OPEN")
    else:
        st.error("🔴 EXIT BARRIER CLOSED")

p1, p2, p3 = st.columns(3)
with p1:
    if st.button("💳 Simulate payment", use_container_width=True):
        if not st.session_state.plate:
            st.error("Identify a vehicle first.")
        else:
            st.session_state.payment_verified = True
            st.success("Demo payment verified.")
with p2:
    if st.button("⚡ Use autopay", use_container_width=True):
        if st.session_state.autopay:
            st.session_state.payment_verified = True
            st.success("Demo autopay completed.")
        else:
            st.warning("Autopay is not enabled for this vehicle.")
with p3:
    if st.button("🔓 Release barrier", use_container_width=True):
        if st.session_state.payment_verified:
            st.session_state.barrier_open = True
            st.success("Barrier released. Vehicle may exit.")
        else:
            st.error("Payment must be verified before release.")

if st.session_state.payment_verified:
    st.success("Payment status: PAID")
else:
    st.warning("Payment status: UNPAID")

if st.session_state.barrier_open:
    if st.button("✅ Complete exit and reset session", use_container_width=True):
        add_session(
            st.session_state.plate,
            st.session_state.duration,
            amount,
            "Paid" if st.session_state.payment_verified else "Unpaid",
            "Opened",
        )
        st.session_state.payment_verified = False
        st.session_state.barrier_open = False
        st.session_state.detected = False
        st.success("Exit recorded. Barrier closed for the next vehicle.")
        st.rerun()

st.divider()

st.subheader("4. Parking session history")
rows = get_sessions()
if rows:
    df = pd.DataFrame(
        rows,
        columns=["ID", "Plate", "Timestamp", "Duration (hours)", "Amount", "Payment", "Barrier"],
    )
    st.dataframe(df, use_container_width=True, hide_index=True)
else:
    st.info("No completed parking sessions yet. Run the demo once to create a record.")

st.caption("Prototype only: all owner data and payments are fictional. No real payment is processed.")
