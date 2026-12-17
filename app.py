"""SmartPark Streamlit application."""

from __future__ import annotations

import pandas as pd
import streamlit as st
from PIL import Image

from smartpark import (
    ParkingRepository,
    calculate_fee,
    is_valid_indian_plate,
    load_settings,
    normalize_plate,
    read_plate,
)

st.set_page_config(page_title="SmartPark ANPR", page_icon="🚗", layout="wide")

settings = load_settings()
repo = ParkingRepository(settings.db_path)
repo.seed_demo_data()

VEHICLE_TYPES = list(settings.hourly_rates.keys())

defaults = {
    "plate": "CG07AB1234",
    "owner": "Aarav Sharma",
    "vehicle_type": "Car",
    "autopay": True,
    "duration": 2.0,
    "payment_verified": False,
    "barrier_open": False,
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val


def barrier_label() -> str:
    return "OPEN" if st.session_state.barrier_open else "CLOSED"


st.title("🚗 SmartPark ANPR & Automated Exit Control")
st.caption(
    "OpenCV + Tesseract license plate recognition, vehicle-type tariffs, SQLite audit ledger, and barrier simulation"
)

rows = repo.list_sessions()
revenue = repo.total_paid_revenue()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Vehicles processed", len(rows))
c2.metric("Verified revenue", f"{settings.currency_symbol}{revenue:.2f}")
c3.metric("Barrier", barrier_label())
c4.metric("OCR format valid", "Yes" if is_valid_indian_plate(st.session_state.plate) else "Manual / Custom")

st.divider()

left, right = st.columns(2)

with left:
    st.subheader("1. Vehicle recognition")
    upload = st.file_uploader("Upload a vehicle / plate image", type=["png", "jpg", "jpeg", "webp"])
    camera = st.camera_input("Or capture via camera")
    source_image = upload or camera
    if source_image is not None:
        captured = Image.open(source_image)
        st.image(captured, caption="Input image", use_container_width=True)
        if st.button("Run number plate OCR", use_container_width=True):
            detected = read_plate(captured, tesseract_cmd=settings.tesseract_cmd)
            if detected:
                st.session_state.plate = detected
                st.success(f"OCR detected plate: {detected}")
            else:
                st.warning("OCR could not read a plate confidently. Use the manual plate field below.")

    manual = st.text_input(
        "Plate number (OCR output / manual override)",
        value=st.session_state.plate,
        help="Format example: CG07AB1234",
    )
    st.session_state.plate = normalize_plate(manual)

    if st.button("Load vehicle record", use_container_width=True):
        record = repo.get_vehicle(st.session_state.plate)
        if record:
            st.session_state.owner = record.owner
            st.session_state.vehicle_type = record.vehicle_type
            st.session_state.autopay = record.autopay
            st.success("Loaded registered vehicle record.")
        else:
            st.info("Unregistered vehicle. Enter details on the right to register.")

with right:
    st.subheader("2. Vehicle profile")
    st.session_state.owner = st.text_input("Owner name", st.session_state.owner)
    current_idx = VEHICLE_TYPES.index(st.session_state.vehicle_type) if st.session_state.vehicle_type in VEHICLE_TYPES else 1
    st.session_state.vehicle_type = st.selectbox("Vehicle type", VEHICLE_TYPES, index=current_idx)
    st.session_state.autopay = st.checkbox("Autopay authorization enabled", value=st.session_state.autopay)

    if st.button("Save vehicle record", use_container_width=True):
        if not st.session_state.plate:
            st.error("Enter a valid alphanumeric plate number first.")
        else:
            saved = repo.save_vehicle(
                st.session_state.plate,
                st.session_state.owner,
                st.session_state.vehicle_type,
                st.session_state.autopay,
            )
            st.success(f"Saved {saved.plate} ({saved.vehicle_type}).")

st.divider()

st.subheader("3. Parking tariff & exit barrier")
col_a, col_b, col_c = st.columns(3)
with col_a:
    st.session_state.duration = st.number_input(
        "Parking duration (hours)",
        min_value=settings.min_billable_hours,
        max_value=settings.max_billable_hours,
        value=float(st.session_state.duration),
        step=0.5,
    )
fee = calculate_fee(st.session_state.duration, st.session_state.vehicle_type, settings)
with col_b:
    st.metric(f"Rate ({fee.vehicle_type})", f"{settings.currency_symbol}{fee.hourly_rate:.0f}/hr")
with col_c:
    st.metric("Amount due", f"{settings.currency_symbol}{fee.amount_due:.2f}")

s1, s2 = st.columns(2)
with s1:
    st.info(f"**Plate:** {st.session_state.plate or 'Not set'}\n\n**Owner:** {st.session_state.owner}")
with s2:
    if st.session_state.barrier_open:
        st.success("EXIT BARRIER: OPEN")
    else:
        st.error("EXIT BARRIER: CLOSED")

p1, p2, p3 = st.columns(3)
with p1:
    if st.button("Simulate payment", use_container_width=True):
        if not st.session_state.plate:
            st.error("Identify a vehicle first.")
        else:
            st.session_state.payment_verified = True
            st.success("Payment verified.")
with p2:
    if st.button("Use autopay", use_container_width=True):
        if st.session_state.autopay and st.session_state.plate:
            st.session_state.payment_verified = True
            st.success("Autopay authorized.")
        else:
            st.warning("Autopay is disabled for this vehicle or plate is empty.")
with p3:
    if st.button("Release barrier", use_container_width=True):
        if st.session_state.payment_verified:
            st.session_state.barrier_open = True
            st.success("Barrier released.")
        else:
            st.error("Payment must be verified before opening the exit barrier.")

if st.session_state.barrier_open and st.button("Complete exit & log session", use_container_width=True):
    repo.add_session(
        st.session_state.plate,
        fee.duration_hours,
        fee.amount_due,
        "Paid" if st.session_state.payment_verified else "Unpaid",
        "Opened",
    )
    st.session_state.payment_verified = False
    st.session_state.barrier_open = False
    st.success("Session recorded and barrier closed.")
    st.rerun()

st.divider()

h_left, h_right = st.columns([3, 1])
with h_left:
    st.subheader("4. Session audit log")
with h_right:
    if rows:
        st.download_button(
            "Export CSV",
            data=repo.export_sessions_csv(),
            file_name="smartpark_sessions.csv",
            mime="text/csv",
            use_container_width=True,
        )

if rows:
    df = pd.DataFrame(
        rows,
        columns=["ID", "Plate", "Timestamp", "Duration (hours)", "Amount", "Payment", "Barrier"],
    )
    st.dataframe(df, use_container_width=True, hide_index=True)
else:
    st.info("No parking sessions logged yet.")
