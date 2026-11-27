"""SQLite persistence for saved Open-Meteo weather snapshots."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("WEATHER_DB_PATH", BASE_DIR / "data" / "weather.db"))


@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(DB_PATH, timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.create_function(
        "casefold",
        1,
        lambda value: value.casefold() if value is not None else "",
    )
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS weather_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                external_id INTEGER NOT NULL CHECK (external_id > 0),
                city TEXT NOT NULL CHECK (length(trim(city)) > 0),
                country TEXT NOT NULL DEFAULT '',
                admin1 TEXT NOT NULL DEFAULT '',
                latitude REAL NOT NULL CHECK (latitude BETWEEN -90 AND 90),
                longitude REAL NOT NULL CHECK (longitude BETWEEN -180 AND 180),
                timezone TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                temperature_c REAL NOT NULL CHECK (temperature_c BETWEEN -100 AND 80),
                feels_like_c REAL NOT NULL CHECK (feels_like_c BETWEEN -100 AND 80),
                humidity_pct INTEGER NOT NULL CHECK (humidity_pct BETWEEN 0 AND 100),
                precipitation_mm REAL NOT NULL CHECK (precipitation_mm >= 0),
                wind_kmh REAL NOT NULL CHECK (wind_kmh >= 0),
                weather_code INTEGER NOT NULL CHECK (weather_code >= 0),
                description TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '' CHECK (length(note) <= 500),
                saved_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                UNIQUE (external_id, observed_at)
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_weather_records_city "
            "ON weather_records(city COLLATE NOCASE)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_weather_records_saved_at "
            "ON weather_records(saved_at DESC)"
        )


def save_record(snapshot: dict[str, Any]) -> dict[str, Any]:
    fields = (
        "external_id",
        "city",
        "country",
        "admin1",
        "latitude",
        "longitude",
        "timezone",
        "observed_at",
        "temperature_c",
        "feels_like_c",
        "humidity_pct",
        "precipitation_mm",
        "wind_kmh",
        "weather_code",
        "description",
    )
    values = [snapshot[field] for field in fields]
    with _connect() as connection:
        cursor = connection.execute(
            f"INSERT INTO weather_records ({', '.join(fields)}) "
            f"VALUES ({', '.join('?' for _ in fields)})",
            values,
        )
        row = connection.execute(
            "SELECT * FROM weather_records WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
    return dict(row)


def list_records(
    search: str | None = None,
    min_temperature: float | None = None,
    max_temperature: float | None = None,
) -> list[dict[str, Any]]:
    conditions: list[str] = []
    parameters: list[Any] = []
    if search:
        conditions.append(
            "(casefold(city) LIKE casefold(?) OR casefold(country) LIKE casefold(?) "
            "OR casefold(note) LIKE casefold(?))"
        )
        pattern = f"%{search}%"
        parameters.extend((pattern, pattern, pattern))
    if min_temperature is not None:
        conditions.append("temperature_c >= ?")
        parameters.append(min_temperature)
    if max_temperature is not None:
        conditions.append("temperature_c <= ?")
        parameters.append(max_temperature)
    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    with _connect() as connection:
        rows = connection.execute(
            f"SELECT * FROM weather_records {where_clause} "
            "ORDER BY saved_at DESC, id DESC",
            parameters,
        ).fetchall()
    return [dict(row) for row in rows]


def get_record(record_id: int) -> dict[str, Any] | None:
    with _connect() as connection:
        row = connection.execute(
            "SELECT * FROM weather_records WHERE id = ?", (record_id,)
        ).fetchone()
    return dict(row) if row else None


def update_note(record_id: int, note: str) -> dict[str, Any] | None:
    with _connect() as connection:
        cursor = connection.execute(
            "UPDATE weather_records SET note = ? WHERE id = ?", (note, record_id)
        )
        if cursor.rowcount == 0:
            return None
        row = connection.execute(
            "SELECT * FROM weather_records WHERE id = ?", (record_id,)
        ).fetchone()
    return dict(row)


def delete_record(record_id: int) -> bool:
    with _connect() as connection:
        cursor = connection.execute(
            "DELETE FROM weather_records WHERE id = ?", (record_id,)
        )
    return cursor.rowcount > 0


def get_analysis() -> dict[str, Any]:
    with _connect() as connection:
        summary = connection.execute(
            """
            SELECT COUNT(*) AS count,
                   AVG(temperature_c) AS average_temperature_c,
                   MIN(temperature_c) AS min_temperature_c,
                   MAX(temperature_c) AS max_temperature_c
            FROM weather_records
            """
        ).fetchone()
    return dict(summary)


if __name__ == "__main__":
    init_db()
    print(f"База данных готова: {DB_PATH}")
