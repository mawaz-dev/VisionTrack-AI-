"""Deterministic class-aware geometric tracking and observed line-crossing events."""
from dataclasses import dataclass
from pathlib import Path

from visiontrack.dataset import WIDTH, HEIGHT, decode_frame, read_verified
from visiontrack.detection import Detection, detect, classify


def center2(box):
    """Doubled pixel center coordinates: no floating-point tie ambiguity."""
    return box.x1 + box.x2, box.y1 + box.y2


@dataclass
class Track:
    track_id: int
    detection: Detection
    last_frame: int
    side: int


class Tracker:
    def __init__(self, max_distance=16, max_missed=2, line_x=WIDTH // 2):
        if type(max_distance) is not int or not 1 <= max_distance <= WIDTH:
            raise ValueError("max_distance must be a positive bounded integer")
        if type(max_missed) is not int or not 0 <= max_missed <= 10:
            raise ValueError("max_missed must be in [0,10]")
        if type(line_x) is not int or not 0 < line_x < WIDTH:
            raise ValueError("line_x must be inside the frame")
        self.max_distance = max_distance
        self.max_missed = max_missed
        self.line_x = line_x
        self.active = {}
        self.next_id = 1
        self.last_frame = -1
        self.counts = {"left_to_right": 0, "right_to_left": 0}

    def side(self, detection):
        x, _ = center2(detection.box)
        return (x > 2 * self.line_x) - (x < 2 * self.line_x)

    def step(self, frame, detections):
        if type(frame) is not int or frame != self.last_frame + 1:
            raise ValueError("Frames must be consecutive starting at zero")
        ds = sorted(detections, key=lambda d: (d.label, d.box.as_list(), d.area))
        self.active = {tid: track for tid, track in self.active.items()
                       if frame - track.last_frame - 1 <= self.max_missed}
        candidates = []
        for tid, track in self.active.items():
            x1, y1 = center2(track.detection.box)
            gap = frame - track.last_frame
            limit = (2 * self.max_distance * gap) ** 2
            for index, detection in enumerate(ds):
                if detection.label != track.detection.label:
                    continue
                x2, y2 = center2(detection.box)
                distance = (x1-x2)**2 + (y1-y2)**2
                if distance <= limit:
                    candidates.append((distance, tid, index))
        # Greedy nearest-centroid assignment, explicit one-to-one usage.
        assignments, used = {}, set()
        for _, tid, index in sorted(candidates):
            if tid not in used and index not in assignments:
                assignments[index] = tid
                used.add(tid)
        rows, events = [], []
        for index, detection in enumerate(ds):
            side = self.side(detection)
            if index in assignments:
                tid = assignments[index]
                track = self.active[tid]
                adjacent = track.last_frame == frame - 1
                # Do not infer crossings during missed frames. A center exactly
                # on the line preserves the previous observed side until it exits.
                if adjacent and side and track.side and side != track.side:
                    direction = "left_to_right" if side > 0 else "right_to_left"
                    self.counts[direction] += 1
                    events.append({"frame": frame, "track_id": tid, "label": detection.label,
                                   "direction": direction, "line_x": self.line_x})
                track.side = (side or track.side) if adjacent else side
                track.detection = detection
                track.last_frame = frame
            else:
                tid = self.next_id
                self.next_id += 1
                self.active[tid] = Track(tid, detection, frame, side)
            rows.append({"track_id": tid, **detection.to_dict()})
        self.last_frame = frame
        return {"frame": frame, "tracks": sorted(rows, key=lambda row: row["track_id"]),
                "events": sorted(events, key=lambda row: row["track_id"]),
                "cumulative_counts": dict(self.counts)}


def track_dataset(directory, min_area=8, max_distance=16, max_missed=2, line_x=WIDTH // 2, *, classifier=classify, transform=None):
    manifest, annotations = read_verified(directory)
    tracker = Tracker(max_distance, max_missed, line_x)
    rows = []
    # Only filenames are read from verified annotations; truth IDs and boxes never
    # reach the tracker. Detection operates on actual frame bytes.
    for annotation in annotations:
        pixels = decode_frame((Path(directory) / annotation["file"]).read_bytes())
        if transform is not None:
            pixels = transform(pixels)
        rows.append(tracker.step(annotation["frame"], detect(pixels, min_area, classifier=classifier)))
    return {"schema_version": 1, "synthetic_only": True,
            "seed": manifest["seed"], "frame_count": manifest["frames"],
            "algorithm": "class_aware_greedy_nearest_centroid",
            "parameters": {"min_area": min_area, "max_distance": max_distance,
                           "max_missed": max_missed, "line_x": line_x},
            "tracks_created": tracker.next_id - 1, "counts": dict(tracker.counts),
            "frames": rows}
