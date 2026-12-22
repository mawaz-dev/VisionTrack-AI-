"""Observed zone occupancy, transitions and visit duration on verified synthetic scenes."""
from dataclasses import dataclass
import re

from visiontrack.dataset import Box, FPS, MAX_FRAMES, PALETTE, read_verified
from visiontrack.tracking import center2, track_dataset


@dataclass(frozen=True)
class Zone:
    name: str
    box: Box

    def __post_init__(self):
        if not isinstance(self.name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,31}", self.name):
            raise ValueError("Zone name must be a short identifier")
        if not isinstance(self.box, Box):
            raise ValueError("Zone requires a validated Box")

    def contains(self, box):
        """Half-open membership by exact doubled center coordinate."""
        x, y = center2(box)
        z = self.box
        return 2*z.x1 <= x < 2*z.x2 and 2*z.y1 <= y < 2*z.y2


DEFAULT_ZONES = (Zone("center", Box(40, 0, 88, 80)),)


def parse_zones(specs):
    if not specs:
        return DEFAULT_ZONES
    try:
        return tuple(Zone(spec[0], Box(*(int(v) for v in spec[1:]))) for spec in specs)
    except (TypeError, ValueError) as exc:
        raise ValueError("Expected --zone NAME X1 Y1 X2 Y2 within the 128x80 frame") from exc


def validate_zones(zones):
    zones = tuple(zones)
    if not 1 <= len(zones) <= 8 or any(not isinstance(z, Zone) for z in zones):
        raise ValueError("Provide between one and eight valid zones")
    if len({z.name for z in zones}) != len(zones):
        raise ValueError("Zone names must be unique")
    return zones


def observations(rows, *, truth=False):
    """Normalize prediction or truth rows without allowing duplicate IDs or invalid boxes."""
    if not 1 <= len(rows) <= MAX_FRAMES:
        raise ValueError("Expected a bounded, nonempty frame sequence")
    id_key, object_key = ("object_id", "objects") if truth else ("track_id", "tracks")
    result, labels = [], {}
    for index, row in enumerate(rows):
        if type(row["frame"]) is not int or row["frame"] != index:
            raise ValueError("Frame rows must be contiguous starting at zero")
        frame = {}
        for obj in row[object_key]:
            ident, label = obj[id_key], obj["label"]
            if (type(ident) is not int or ident < 1 or ident in frame or label not in PALETTE
                    or (ident in labels and labels[ident] != label)):
                raise ValueError("Invalid, duplicate or class-changing object identity")
            frame[ident] = (label, Box(*obj["box"]))
            labels[ident] = label
        result.append(frame)
    return result


def summarize_zone(frames, zone):
    previous, active = {}, {}
    occupancy, visits, events = [], [], []

    def close(ident, reason, exit_frame=None):
        visit = active.pop(ident)
        n = visit["last_frame"] - visit["first_frame"] + 1
        visits.append({**visit, "observed_frames": n, "observed_seconds": round(n/FPS, 6),
                       "end_reason": reason, "exit_frame": exit_frame,
                       "complete": visit["start_reason"] == "entry" and reason == "exit"})

    for index, frame in enumerate(frames):
        current = {ident: (label, zone.contains(box)) for ident, (label, box) in frame.items()}
        for ident in sorted(active.keys() - current.keys()):
            # Missing detections are not inferred to have exited the zone.
            close(ident, "missing")
        counts = dict.fromkeys(sorted(PALETTE), 0)
        for ident, (label, inside) in sorted(current.items()):
            was_observed = ident in previous
            was_inside = was_observed and previous[ident][1]
            if inside:
                counts[label] += 1
                if ident not in active:
                    reason = "entry" if was_observed and not was_inside else "unobserved_start"
                    active[ident] = {"id": ident, "label": label, "first_frame": index,
                                     "last_frame": index, "start_reason": reason}
                    if reason == "entry":
                        events.append({"frame": index, "id": ident, "label": label, "type": "entry"})
                active[ident]["last_frame"] = index
            elif ident in active:
                close(ident, "exit", index)
                events.append({"frame": index, "id": ident, "label": label, "type": "exit"})
        occupancy.append({"frame": index, "count": sum(counts.values()), "by_class": counts})
        previous = current
    for ident in sorted(active):
        close(ident, "sequence_end")
    visits.sort(key=lambda v: (v["first_frame"], v["id"]))
    total = sum(row["count"] for row in occupancy)
    if total != sum(visit["observed_frames"] for visit in visits):
        raise RuntimeError("Zone occupancy does not reconcile with visit observations")
    complete = [v for v in visits if v["complete"]]
    return {"occupancy": occupancy, "visits": visits, "events": events,
            "summary": {"entries": sum(e["type"] == "entry" for e in events),
                        "exits": sum(e["type"] == "exit" for e in events),
                        "visits": len(visits), "complete_visits": len(complete),
                        "censored_visits": len(visits)-len(complete),
                        "object_frames": total, "peak_occupancy": max(r["count"] for r in occupancy),
                        "mean_occupancy": round(total/len(frames), 6),
                        "mean_complete_visit_seconds": (round(sum(v["observed_frames"] for v in complete)
                                                               / (len(complete)*FPS), 6)
                                                        if complete else None)}}


def analyze_zones(directory, zones=DEFAULT_ZONES, *, min_area=8, max_distance=16, max_missed=2):
    zones = validate_zones(zones)
    manifest, annotations = read_verified(directory)
    tracked = track_dataset(directory, min_area, max_distance, max_missed)
    predicted_frames = observations(tracked["frames"])
    truth_frames = observations(annotations, truth=True)
    results = {}
    for zone in zones:
        predicted = summarize_zone(predicted_frames, zone)
        expected = summarize_zone(truth_frames, zone)
        errors = [abs(a["count"]-b["count"]) for a, b in zip(predicted["occupancy"], expected["occupancy"])]
        results[zone.name] = {"box": zone.box.as_list(), "observed": predicted, "truth": expected,
                              "evaluation": {
                                  "occupancy_mae": round(sum(errors)/len(errors), 6),
                                  "occupancy_exact_frames": sum(e == 0 for e in errors),
                                  "absolute_errors": {k: abs(predicted["summary"][k] - expected["summary"][k])
                                                      for k in ("entries", "exits", "complete_visits", "object_frames")}}}
    return {"schema_version": 1, "synthetic_only": True, "seed": manifest["seed"],
            "frame_count": manifest["frames"], "fps": FPS, "parameters": tracked["parameters"],
            "membership": "half_open_box_contains_observed_center", "zones": results}
