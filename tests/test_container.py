"""Check explicit container bind without weakening normal API boundaries."""
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from visiontrack.api import create_server
from visiontrack.dataset import export_dataset
from visiontrack.storage import record_run


class ContainerBindingTests(unittest.TestCase):
    def test_explicit_bind_and_host_validation(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            export_dataset(root / "scene", 2026, 12)
            db = root / "demo.sqlite"
            record_run(db, root / "scene")
            with create_server(db, 0) as local:
                self.assertEqual(local.server_address[0], "127.0.0.1")
            with create_server(db, 0, container=True) as service:
                self.assertEqual(service.server_address[0], "0.0.0.0")
                worker = Thread(target=service.serve_forever, daemon=True)
                worker.start()
                try:
                    for host, method, status in (
                        (f"127.0.0.1:{service.server_port}", "GET", 200),
                        ("external.example", "GET", 400),
                        (f"127.0.0.1:{service.server_port}", "POST", 405),
                    ):
                        conn = HTTPConnection("127.0.0.1", service.server_port, timeout=3)
                        try:
                            conn.request(method, "/api/health", headers={"Host": host})
                            response = conn.getresponse()
                            self.assertEqual(response.status, status)
                            response.read()
                        finally:
                            conn.close()
                finally:
                    service.shutdown()
                    worker.join(3)


if __name__ == "__main__":
    unittest.main()
