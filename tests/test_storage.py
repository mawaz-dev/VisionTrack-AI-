from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from visiontrack.dataset import export_dataset
from visiontrack.storage import database, list_runs, record_run, run_details


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "results.sqlite"
        self.data = self.root / "dataset"
        export_dataset(self.data, 2026, 24)

    def test_reconciled_run_and_deduplication(self):
        first = record_run(self.db, self.data)
        second = record_run(self.db, self.data)
        self.assertTrue(first["inserted"])
        self.assertFalse(second["inserted"])
        self.assertEqual(first["run_id"], second["run_id"])
        with database(self.db, readonly=True) as conn:
            self.assertEqual(len(list_runs(conn)), 1)
            row = run_details(conn, first["run_id"])
            self.assertEqual(row["metrics"]["idf1"], 1)
            self.assertEqual(row["metrics"]["tp"], 96)
            self.assertEqual(len(row["frames"]), 24)
            self.assertEqual(len(row["events"]), sum(first["counts"].values()))
            for key in first["counts"]:
                self.assertEqual(row["frames"][-1][key], first["counts"][key])
                self.assertEqual(sum(e["direction"] == key for e in row["events"]), first["counts"][key])
            self.assertIsNone(run_details(conn, "' OR 1=1 --"))
            with self.assertRaises(sqlite3.Error):
                conn.execute("DELETE FROM runs")

    def test_distinct_configuration_and_paging(self):
        first = record_run(self.db, self.data)
        strict = record_run(self.db, self.data, max_distance=1)
        self.assertNotEqual(first["run_id"], strict["run_id"])
        with database(self.db, readonly=True) as conn:
            self.assertEqual(len(list_runs(conn, 1, 1)), 1)
            self.assertEqual(list_runs(conn, 1, 2), [])
            self.assertGreater(run_details(conn, strict["run_id"])["metrics"]["id_switches"], 0)
            self.assertEqual(run_details(conn, strict["run_id"])["max_distance"], 1)
            self.assertEqual(run_details(conn, first["run_id"])["max_distance"], 16)
            with self.assertRaises(ValueError):
                list_runs(conn, 101)

    def test_version_rejection_and_rollback(self):
        with self.assertRaises(RuntimeError):
            with database(self.db):
                raise RuntimeError("abort")
        with sqlite3.connect(self.db) as conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 0)
            self.assertFalse(conn.execute("SELECT 1 FROM sqlite_master").fetchone())
            conn.execute("PRAGMA user_version=99")
        with self.assertRaises(ValueError):
            record_run(self.db, self.data)

    def test_invalid_source_does_not_create_database(self):
        with self.assertRaises((ValueError, OSError)):
            record_run(self.db, self.root / "missing")
        self.assertFalse(self.db.exists())
