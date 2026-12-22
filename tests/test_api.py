from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from visiontrack.api import create_server
from visiontrack.dataset import export_dataset
from visiontrack.storage import record_run


class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        root = Path(cls.temp.name)
        cls.database = root / "results.sqlite"
        export_dataset(root / "data", 2026, 24)
        cls.run_id = record_run(cls.database, root / "data")["run_id"]
        cls.server = create_server(cls.database, 0)
        cls.addClassCleanup(cls.server.server_close)
        thread = Thread(target=cls.server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join, 3)
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, path, method="GET", headers=None):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            conn.request(method, path, headers=headers or {})
            response = conn.getresponse()
            body = response.read()
            self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff")
            self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
            return response.status, json.loads(body) if body else None
        finally:
            conn.close()

    def test_health_paging_and_run_details(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        self.assertEqual(self.request("/api/health")[0], 200)
        status, page = self.request("/api/runs?limit=1&offset=0")
        self.assertEqual(status, 200)
        self.assertEqual(page["runs"][0]["id"], self.run_id)
        self.assertEqual(self.request("/api/runs?offset=1")[1]["runs"], [])
        status, detail = self.request("/api/runs/" + self.run_id)
        self.assertEqual(status, 200)
        self.assertTrue(detail["synthetic_only"])
        self.assertEqual(detail["metrics"]["idf1"], 1)
        self.assertEqual(len(detail["frames"]), 24)
        self.assertEqual(self.request("/api/runs/" + self.run_id, "HEAD"), (200, None))

    def test_bad_queries_and_missing_paths(self):
        for query in ("limit=101", "offset=-1", "limit=NaN", "limit=1&limit=2", "extra=1", "limit"):
            self.assertEqual(self.request("/api/runs?" + query)[0], 400, query)
        self.assertEqual(self.request("/api/runs/" + "0"*64)[0], 404)
        self.assertEqual(self.request("/etc/passwd")[0], 404)
        self.assertEqual(self.request("/api/runs/..")[0], 404)

    def test_no_writes_no_external_host(self):
        self.assertEqual(self.request("/api/runs", "POST")[0], 405)
        self.assertEqual(self.request("/api/runs", headers={"Host": "external.example"})[0], 400)
        self.assertEqual(len(self.request("/api/runs")[1]["runs"]), 1)
