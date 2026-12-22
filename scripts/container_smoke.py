"""Run against the locally published Compose dashboard after it starts."""
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8765"


def get(path):
    with urlopen(BASE + path, timeout=3) as response:
        return response.read()


def main():
    for attempt in range(30):
        try:
            health = json.loads(get("/api/health"))
            break
        except (URLError, TimeoutError, ConnectionError):
            if attempt == 29:
                raise
            time.sleep(1)
    assert health == {"status": "ok", "synthetic_only": True}
    runs = json.loads(get("/api/runs"))["runs"]
    assert len(runs) == 2
    assert {row["max_distance"] for row in runs} == {1, 16}
    for row in runs:
        detail = json.loads(get("/api/runs/" + row["id"]))
        assert len(detail["frames"]) == 24
        assert detail["synthetic_only"] is True
    assert b"VisionTrack" in get("/")
    for req, status in (
        (Request(BASE + "/api/health", headers={"Host": "invalid.example"}), 400),
        (Request(BASE + "/api/runs", method="POST"), 405),
    ):
        try:
            with urlopen(req, timeout=3):
                raise AssertionError("Request was unexpectedly accepted")
        except HTTPError as exc:
            assert exc.code == status
    print("Container HTTP health, sample evidence, dashboard and access checks passed")


if __name__ == "__main__":
    main()
