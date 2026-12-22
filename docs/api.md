# Local analytics API

Start with `python -m visiontrack serve DB --port 8765`. The process only
binds to 127.0.0.1. Stop it with Ctrl+C. It opens the trusted local experiment
database in SQLite read-only mode; it does not expose a filesystem browser.

| GET route | Response |
| --- | --- |
| /api/health | Database readiness |
| /api/runs?limit=50&offset=0 | Stable ID-ordered page of summary rows |
| /api/runs/ID | One run with metrics, frame counts and crossing events |

IDs are 64 lowercase hex characters. Limit is 1–100; offset is 0–1,000,000.
Invalid queries return 400, absent runs 404 and database errors 503.
HEAD is supported; write methods return 405. No CORS or remote binding is
provided. This is a single-process local research tool, not an authenticated
multi-user deployment; do not expose or reverse-proxy it to the internet.
