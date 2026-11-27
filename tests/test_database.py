import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database


SNAPSHOT = {
    "external_id": 703448,
    "city": "Киев",
    "country": "Украина",
    "admin1": "Киев",
    "latitude": 50.45,
    "longitude": 30.52,
    "timezone": "Europe/Kyiv",
    "observed_at": "2026-10-27T11:15",
    "temperature_c": 10.6,
    "feels_like_c": 8.5,
    "humidity_pct": 69,
    "precipitation_mm": 0.0,
    "wind_kmh": 6.4,
    "weather_code": 3,
    "description": "Пасмурно",
}


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temporary_directory.name) / "test.sqlite"
        self.path_patcher = patch.object(database, "DB_PATH", self.database_path)
        self.path_patcher.start()
        database.init_db()

    def tearDown(self):
        self.path_patcher.stop()
        self.temporary_directory.cleanup()

    def test_create_filter_edit_analyze_and_delete(self):
        created = database.save_record(SNAPSHOT)
        self.assertEqual(created["city"], "Киев")
        self.assertEqual(len(database.list_records(search="ки")), 1)
        self.assertEqual(len(database.list_records(min_temperature=11)), 0)

        updated = database.update_note(created["id"], "Прогулка")
        self.assertEqual(updated["note"], "Прогулка")
        self.assertEqual(database.get_analysis()["count"], 1)
        self.assertTrue(database.delete_record(created["id"]))
        self.assertIsNone(database.get_record(created["id"]))

    def test_external_observation_id_and_time_must_be_unique(self):
        database.save_record(SNAPSHOT)
        with self.assertRaises(sqlite3.IntegrityError):
            database.save_record(SNAPSHOT)

    def test_missing_record_update_and_delete_are_reported(self):
        self.assertIsNone(database.update_note(999, "нет"))
        self.assertFalse(database.delete_record(999))


if __name__ == "__main__":
    unittest.main()
