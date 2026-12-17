"""SQLite repository for SmartPark vehicles and exit sessions."""

from __future__ import annotations

import csv
import io
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Iterator

from .ocr import normalize_plate


@dataclass(frozen=True)
class VehicleRecord:
    plate: str
    owner: str
    vehicle_type: str
    autopay: bool


class ParkingRepository:
    """Context-managed SQLite persistence layer for vehicles and parking sessions."""

    def __init__(self, db_path: str = "smartpark.db") -> None:
        self.db_path = db_path
        self.init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS vehicles (
                    plate TEXT PRIMARY KEY,
                    owner TEXT NOT NULL,
                    vehicle_type TEXT NOT NULL,
                    autopay INTEGER NOT NULL DEFAULT 0
                )"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    plate TEXT NOT NULL,
                    entry_time TEXT NOT NULL,
                    exit_time TEXT NOT NULL,
                    duration_hours REAL NOT NULL,
                    amount REAL NOT NULL,
                    payment_status TEXT NOT NULL,
                    barrier_status TEXT NOT NULL
                )"""
            )

    def seed_demo_data(self) -> None:
        demo = [
            ("CG07AB1234", "Aarav Sharma", "Car", 1),
            ("MH12XY7788", "Rohan Kulkarni", "Car", 0),
            ("DL01PQ4567", "Priya Nair", "SUV", 1),
        ]
        with self._connect() as conn:
            conn.executemany(
                "INSERT OR IGNORE INTO vehicles(plate, owner, vehicle_type, autopay) VALUES (?, ?, ?, ?)",
                demo,
            )

    def get_vehicle(self, plate: str) -> VehicleRecord | None:
        clean = normalize_plate(plate)
        if not clean:
            return None
        with self._connect() as conn:
            row = conn.execute(
                "SELECT plate, owner, vehicle_type, autopay FROM vehicles WHERE plate = ?",
                (clean,),
            ).fetchone()
        if not row:
            return None
        return VehicleRecord(
            plate=row["plate"],
            owner=row["owner"],
            vehicle_type=row["vehicle_type"],
            autopay=bool(row["autopay"]),
        )

    def save_vehicle(
        self, plate: str, owner: str, vehicle_type: str, autopay: bool
    ) -> VehicleRecord:
        clean = normalize_plate(plate)
        if not clean:
            raise ValueError("Plate number must contain alphanumeric characters")
        clean_owner = (owner or "").strip() or "Walk-in Driver"
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO vehicles(plate, owner, vehicle_type, autopay)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(plate) DO UPDATE SET
                    owner = excluded.owner,
                    vehicle_type = excluded.vehicle_type,
                    autopay = excluded.autopay""",
                (clean, clean_owner, vehicle_type, int(bool(autopay))),
            )
        return VehicleRecord(
            plate=clean,
            owner=clean_owner,
            vehicle_type=vehicle_type,
            autopay=bool(autopay),
        )

    def add_session(
        self,
        plate: str,
        duration_hours: float,
        amount: float,
        payment_status: str,
        barrier_status: str,
    ) -> int:
        clean = normalize_plate(plate)
        if not clean:
            raise ValueError("Plate number must contain alphanumeric characters")
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            cursor = conn.execute(
                """INSERT INTO sessions(
                    plate, entry_time, exit_time, duration_hours, amount, payment_status, barrier_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    clean,
                    now,
                    now,
                    float(duration_hours),
                    float(amount),
                    payment_status,
                    barrier_status,
                ),
            )
            return int(cursor.lastrowid)

    def list_sessions(self) -> list[tuple]:
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT id, plate, entry_time, duration_hours, amount, payment_status, barrier_status
                FROM sessions ORDER BY id DESC"""
            ).fetchall()
        return [tuple(r) for r in rows]

    def total_paid_revenue(self) -> float:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COALESCE(SUM(amount), 0.0) AS total FROM sessions WHERE payment_status = 'Paid'"
            ).fetchone()
        return round(float(row["total"]), 2)

    def export_sessions_csv(self) -> str:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["ID", "Plate", "Timestamp", "DurationHours", "Amount", "Payment", "Barrier"])
        writer.writerows(self.list_sessions())
        return buf.getvalue()
