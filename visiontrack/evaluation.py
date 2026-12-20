"""Class-aware tracking association, identity preservation and counting evaluation."""
from collections import Counter
from fractions import Fraction

from visiontrack.dataset import Box, WIDTH, read_verified
from visiontrack.detection import Detection, match
from visiontrack.model import classifier, scaled, validate
from visiontrack.tracking import track_dataset


def ratio(numerator, denominator):
    return round(float(Fraction(numerator, denominator)), 6) if denominator else None


def global_identity_assignment(weights, truth_ids):
    """Maximize total matched observations with one global predicted ID per truth ID.

    The synthetic contract has four identities; an eight-identity bound makes
    bitmask dynamic programming exact and inexpensive even with fragmented IDs.
    """
    truth_ids = sorted(set(truth_ids))
    if len(truth_ids) > 8:
        raise ValueError("Identity evaluation supports at most eight ground-truth IDs")
    positions = {ident: i for i, ident in enumerate(truth_ids)}
    by_prediction = {}
    for (pred, truth), count in weights.items():
        if truth not in positions or type(count) is not int or count <= 0:
            raise ValueError("Invalid identity association weight")
        by_prediction.setdefault(pred, []).append((truth, count))
    # map used-truth bitmask to (score, sorted mapping pairs)
    states = {0: (0, ())}
    for pred, choices in sorted(by_prediction.items()):
        new = dict(states)
        for mask, (score, pairs) in states.items():
            for truth, weight in sorted(choices):
                bit = 1 << positions[truth]
                if mask & bit:
                    continue
                candidate = (score + weight, pairs + ((pred, truth),))
                key = mask | bit
                if key not in new or candidate[0] > new[key][0] or (
                        candidate[0] == new[key][0] and candidate[1] < new[key][1]):
                    new[key] = candidate
        states = new
    best = min(states.values(), key=lambda item: (-item[0], item[1]))
    return best[0], list(best[1])


def score_sequence(annotations, rows):
    """Match boxes frame-by-frame and report identity and detection evidence."""
    if len(annotations) != len(rows):
        raise ValueError("Ground truth and tracker frame counts differ")
    truth_total = prediction_total = tp = switches = fragments = 0
    overlaps = []
    truth_ids = set()
    last = {}
    weights = Counter()
    evidence = []
    for expected_frame, (truth_row, predicted_row) in enumerate(zip(annotations, rows)):
        if truth_row["frame"] != expected_frame or predicted_row["frame"] != expected_frame:
            raise ValueError("Evaluation requires contiguous aligned frames")
        truth = truth_row["objects"]
        tracks = predicted_row["tracks"]
        ids = [t["object_id"] for t in truth]
        predictions = [t["track_id"] for t in tracks]
        if (any(type(i) is not int or i < 1 for i in ids + predictions)
                or len(set(ids)) != len(ids) or len(set(predictions)) != len(predictions)):
            raise ValueError("Duplicate or invalid identity in a frame")
        truth_ids.update(ids)
        detections = [Detection(t["label"], Box(*t["box"]), t["area"]) for t in tracks]
        associations = match(detections, truth)
        truth_total += len(truth)
        prediction_total += len(tracks)
        tp += len(associations)
        frame_pairs = []
        for pi, gi, overlap in associations:
            pred, ident = predictions[pi], ids[gi]
            weights[pred, ident] += 1
            overlaps.append(overlap)
            switched = fragmented = False
            if ident in last:
                previous_id, previous_frame = last[ident]
                switched = previous_id != pred
                fragmented = expected_frame > previous_frame + 1
                switches += int(switched)
                fragments += int(fragmented)
            last[ident] = (pred, expected_frame)
            frame_pairs.append({"truth_id": ident, "track_id": pred, "iou": round(float(overlap), 6),
                                "id_switch": switched, "fragment_after_gap": fragmented})
        evidence.append({"frame": expected_frame, "matches": frame_pairs,
                         "fp": len(tracks)-len(associations), "fn": len(truth)-len(associations)})
    fp, fn = prediction_total - tp, truth_total - tp
    idtp, mapping = global_identity_assignment(weights, truth_ids)
    idfp, idfn = prediction_total-idtp, truth_total-idtp
    return {
        "truth_observations": truth_total, "predicted_observations": prediction_total,
        "tp": tp, "fp": fp, "fn": fn, "id_switches": switches, "fragmentations": fragments,
        "mota": ratio(truth_total-fp-fn-switches, truth_total),
        "mean_matched_iou": ratio(sum(overlaps), tp),
        "idtp": idtp, "idfp": idfp, "idfn": idfn,
        "id_precision": ratio(idtp, idtp+idfp), "id_recall": ratio(idtp, idtp+idfn),
        "idf1": ratio(2*idtp, 2*idtp+idfp+idfn),
        "identity_assignment": [{"track_id": a, "truth_id": b, "matched_observations": weights[a,b]}
                                for a, b in mapping],
        "frames": evidence,
    }


def truth_crossings(annotations, line_x):
    """Compute expected crossing events directly from continuous truth observations."""
    previous = {}
    events = []
    for frame in annotations:
        now = {}
        for obj in frame["objects"]:
            ident = obj["object_id"]
            x1, _, x2, _ = obj["box"]
            side = (x1+x2 > 2*line_x) - (x1+x2 < 2*line_x)
            before = previous.get(ident, 0)
            if before and side and before != side:
                events.append({"frame": frame["frame"], "truth_id": ident, "label": obj["label"],
                               "direction": "left_to_right" if side > 0 else "right_to_left"})
            now[ident] = side or before
        previous = now
    return events


def evaluate_tracking(directory, envelope=None, line_x=WIDTH // 2):
    manifest, annotations = read_verified(directory)
    if envelope is not None:
        model = validate(envelope)
        if model["training"]["seed"] == manifest["seed"]:
            raise ValueError("Model tracking study requires a different synthetic seed")
    expected_events = truth_crossings(annotations, line_x)
    directions = ("left_to_right", "right_to_left")
    expected = {key: sum(event["direction"] == key for event in expected_events) for key in directions}
    scenarios = [("clean_default", {}),
                 ("clean_strict_gate", {"max_distance": 1}),
                 ("dimmed_threshold", {"transform": lambda p: scaled(p, 60)})]
    if envelope is not None:
        scenarios.append(("dimmed_learned", {"transform": lambda p: scaled(p, 60),
                                             "classifier": classifier(envelope)}))
    studies = {}
    for name, options in scenarios:
        result = track_dataset(directory, line_x=line_x, **options)
        scores = score_sequence(annotations, result["frames"])
        observed_events = [e for row in result["frames"] for e in row["events"]]
        # Independent aggregation guards against report count inconsistencies.
        observed = {key: sum(event["direction"] == key for event in observed_events) for key in directions}
        if observed != result["counts"]:
            raise ValueError("Tracker count does not reconcile with observed events")
        studies[name] = {"metrics": scores, "parameters": result["parameters"],
                         "tracks_created": result["tracks_created"],
                         "observed_counts": observed,
                         "absolute_count_error": {key: abs(observed[key]-expected[key]) for key in directions},
                         "events": observed_events}
    return {"schema_version": 1, "synthetic_only": True, "seed": manifest["seed"],
            "frames": manifest["frames"], "iou_threshold": 0.5,
            "identity_method": "global_max_weight_on_selected_frame_matches",
            "line_x": line_x, "brightness_stress_percent": 60,
            "model_sha256": envelope["sha256"] if envelope else None,
            "expected_counts": expected, "truth_events": expected_events, "studies": studies}
