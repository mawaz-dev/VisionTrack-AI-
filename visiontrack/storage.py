"""Transactional, versioned storage for verified synthetic tracking experiments."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import sqlite3

from visiontrack.dataset import canonical, read_verified
from visiontrack.evaluation import score_sequence, truth_crossings
from visiontrack.model import classifier
from visiontrack.tracking import track_dataset

VERSION = 1
DIRECTIONS = ("left_to_right", "right_to_left")
METRICS = ("truth_observations", "predicted_observations", "tp", "fp", "fn",
           "id_switches", "fragmentations", "mota", "mean_matched_iou", "idf1")

SCHEMA = (
    """CREATE TABLE runs (
        id TEXT PRIMARY KEY, seed INTEGER NOT NULL, frame_count INTEGER NOT NULL,
        line_x INTEGER NOT NULL, min_area INTEGER NOT NULL, max_distance INTEGER NOT NULL,
        max_missed INTEGER NOT NULL, tracks_created INTEGER NOT NULL,
        model_sha256 TEXT, left_to_right INTEGER NOT NULL, right_to_left INTEGER NOT NULL,
        expected_left_to_right INTEGER NOT NULL, expected_right_to_left INTEGER NOT NULL
    )""",
    """CREATE TABLE frames (
        run_id TEXT NOT NULL REFERENCES runs(id), frame INTEGER NOT NULL,
        visible_tracks INTEGER NOT NULL, left_to_right INTEGER NOT NULL,
        right_to_left INTEGER NOT NULL, PRIMARY KEY(run_id, frame)
    )""",
    """CREATE TABLE events (
        run_id TEXT NOT NULL, frame INTEGER NOT NULL, track_id INTEGER NOT NULL,
        label TEXT NOT NULL, direction TEXT NOT NULL
            CHECK(direction IN ('left_to_right','right_to_left')),
        PRIMARY KEY(run_id, frame, track_id),
        FOREIGN KEY(run_id, frame) REFERENCES frames(run_id, frame)
    )""",
    """CREATE TABLE metrics (
        run_id TEXT NOT NULL REFERENCES runs(id), name TEXT NOT NULL, value NUMERIC,
        PRIMARY KEY(run_id, name)
    )""",
)


@contextmanager
def database(path, *, readonly=False):
    """Open a fixed local SQLite file; reject unknown schemas instead of migrating."""
    path = Path(path).resolve()
    connection = sqlite3.connect(path.as_uri() + ("?mode=ro" if readonly else "?mode=rwc"),
                                 uri=True, timeout=5)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        if not readonly:
            connection.execute("BEGIN IMMEDIATE")
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version == 0 and not readonly:
            if connection.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
                raise ValueError("Refusing to initialize a non-empty unversioned database")
            for statement in SCHEMA:
                connection.execute(statement)
            connection.execute(f"PRAGMA user_version={VERSION}")
        elif version != VERSION:
            raise ValueError("Unsupported VisionTrack database schema version")
        yield connection
        if not readonly:
            connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def record_run(path, directory, *, model=None, min_area=8, max_distance=16, max_missed=2, line_x=64):
    """Compute evidence from a verified synthetic dataset before making any writes."""
    _, annotations = read_verified(directory)
    options = {"classifier": classifier(model)} if model is not None else {}
    report = track_dataset(directory, min_area, max_distance, max_missed, line_x, **options)
    scores = score_sequence(annotations, report["frames"])
    model_sha = model["sha256"] if model is not None else None
    expected_events = truth_crossings(annotations, line_x)
    expected = {d: sum(e["direction"] == d for e in expected_events) for d in DIRECTIONS}
    run_id = sha256(canonical({"report": report, "metrics": scores, "model_sha256": model_sha})).hexdigest()
    with database(path) as db:
        existing = db.execute("SELECT id FROM runs WHERE id=?", (run_id,)).fetchone()
        if not existing:
            db.execute("INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (run_id, report["seed"], report["frame_count"], line_x,
                        min_area, max_distance, max_missed, report["tracks_created"],
                        model_sha, *(report["counts"][d] for d in DIRECTIONS),
                        *(expected[d] for d in DIRECTIONS)))
            for row in report["frames"]:
                db.execute("INSERT INTO frames VALUES (?, ?, ?, ?, ?)",
                           (run_id, row["frame"], len(row["tracks"]),
                            *(row["cumulative_counts"][d] for d in DIRECTIONS)))
                db.executemany("INSERT INTO events VALUES (?, ?, ?, ?, ?)",
                               [(run_id, e["frame"], e["track_id"], e["label"], e["direction"])
                                for e in row["events"]])
            db.executemany("INSERT INTO metrics VALUES (?, ?, ?)",
                           [(run_id, name, scores[name]) for name in METRICS])
        return {"run_id": run_id, "inserted": not bool(existing),
                "frame_count": report["frame_count"], "counts": report["counts"]}


def list_runs(db, limit=50, offset=0):
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be in [1,100]")
    if type(offset) is not int or not 0 <= offset <= 1_000_000:
        raise ValueError("offset must be in [0,1000000]")
    return [dict(row) for row in db.execute("SELECT * FROM runs ORDER BY id LIMIT ? OFFSET ?",
                                           (limit, offset))]


def run_details(db, run_id):
    row = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
    if row is None:
        return None
    result = dict(row)
    result["synthetic_only"] = True
    result["metrics"] = {item["name"]: item["value"] for item in db.execute(
        "SELECT name,value FROM metrics WHERE run_id=? ORDER BY name", (run_id,))}
    result["frames"] = [dict(item) for item in db.execute(
        """SELECT frame,visible_tracks,left_to_right,right_to_left FROM frames
           WHERE run_id=? ORDER BY frame""", (run_id,))]
    result["events"] = [dict(item) for item in db.execute(
        "SELECT frame,track_id,label,direction FROM events WHERE run_id=? ORDER BY frame,track_id",
        (run_id,))]
    return result
