from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from visiontrack.api import create_server
from visiontrack.storage import database


class DashboardTests(unittest.TestCase):
    def test_static_assets_are_local_and_allowlisted(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty.sqlite"
            with database(path):
                pass
            with create_server(path, 0) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    for url, content_type, marker in (
                        ("/", "text/html", b"Experiment overview"),
                        ("/assets/dashboard.css", "text/css", b".metrics"),
                        ("/assets/dashboard.js", "text/javascript", b"/api/runs"),
                    ):
                        with self.subTest(url=url):
                            conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                            conn.request("GET", url)
                            result = conn.getresponse()
                            data = result.read()
                            self.assertEqual(result.status, 200)
                            self.assertTrue(result.getheader("Content-Type").startswith(content_type))
                            self.assertIn("frame-ancestors 'none'", result.getheader("Content-Security-Policy"))
                            self.assertIn(marker, data)
                            conn.close()
                    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                    conn.request("GET", "/assets/../api.py")
                    result = conn.getresponse()
                    self.assertEqual(result.status, 404)
                    result.read()
                    conn.close()
                finally:
                    server.shutdown()
                    thread.join(3)
