"""Pixel-driven connected-component detection and class-aware IoU evaluation."""
from collections import deque
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from visiontrack.dataset import Box, HEIGHT, WIDTH, PALETTE, decode_frame, read_verified


@dataclass(frozen=True)
class Detection:
    label: str
    box: Box
    area: int

    def __post_init__(self):
        if self.label not in PALETTE:
            raise ValueError("Unknown class")
        if type(self.area) is not int or not 1 <= self.area <= (self.box.x2 - self.box.x1) * (self.box.y2 - self.box.y1):
            raise ValueError("Invalid component area")

    def to_dict(self):
        return {"label": self.label, "box": self.box.as_list(), "area": self.area}


def classify(r, g, b):
    """Accept only bright, strongly dominant RGB channels."""
    for label, primary, other1, other2 in (
            ("red", r, g, b), ("green", g, r, b), ("blue", b, r, g)):
        if primary >= 150 and primary >= max(other1, other2) + 75:
            return label
    return None


def detect(pixels, min_area=8, *, classifier=classify):
    if len(pixels) != WIDTH * HEIGHT * 3:
        raise ValueError("Invalid RGB frame size")
    if type(min_area) is not int or not 1 <= min_area <= WIDTH * HEIGHT:
        raise ValueError("Invalid minimum component area")
    labels = [classifier(*pixels[i:i + 3]) for i in range(0, len(pixels), 3)]
    detections = []
    for index, label in enumerate(labels):
        if label is None:
            continue
        labels[index] = None
        queue = deque([index])
        x1 = x2 = index % WIDTH
        y1 = y2 = index // WIDTH
        area = 0
        while queue:
            point = queue.popleft()
            x, y = point % WIDTH, point // WIDTH
            x1, x2, y1, y2 = min(x1, x), max(x2, x), min(y1, y), max(y2, y)
            area += 1
            # Four-connected components; diagonal contact is not adjacency.
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < WIDTH and 0 <= ny < HEIGHT:
                    neighbor = ny * WIDTH + nx
                    if labels[neighbor] == label:
                        labels[neighbor] = None
                        queue.append(neighbor)
        if area >= min_area:
            detections.append(Detection(label, Box(x1, y1, x2 + 1, y2 + 1), area))
    return sorted(detections, key=lambda d: (d.label, d.box.as_list()))


def iou(a, b):
    w = max(0, min(a.x2, b.x2) - max(a.x1, b.x1))
    h = max(0, min(a.y2, b.y2) - max(a.y1, b.y1))
    intersection = w * h
    union = (a.x2-a.x1)*(a.y2-a.y1) + (b.x2-b.x1)*(b.y2-b.y1) - intersection
    return Fraction(intersection, union)


def match(detections, truth, threshold=Fraction(1, 2)):
    """Maximum-cardinality one-to-one class-aware matches, deterministic tie order."""
    threshold = Fraction(threshold)
    if not 0 < threshold <= 1:
        raise ValueError("IoU threshold must be in (0, 1]")
    boxes = [Box(*item["box"]) for item in truth]
    allowed = []
    for detection in detections:
        candidates = [(iou(detection.box, box), j) for j, box in enumerate(boxes)
                      if detection.label == truth[j]["label"]]
        allowed.append([j for score, j in sorted(candidates, key=lambda p: (-p[0], p[1]))
                        if score >= threshold])
    matched = {}

    def augment(index, seen):
        for j in allowed[index]:
            if j in seen:
                continue
            seen.add(j)
            if j not in matched or augment(matched[j], seen):
                matched[j] = index
                return True
        return False

    for index in range(len(detections)):
        augment(index, set())
    return [(i, j, iou(detections[i].box, boxes[j])) for j, i in sorted(matched.items())]


def metrics(tp, fp, fn, overlaps):
    return {"tp": tp, "fp": fp, "fn": fn,
            "precision": round(tp / (tp + fp), 6) if tp + fp else None,
            "recall": round(tp / (tp + fn), 6) if tp + fn else None,
            "f1": round(2 * tp / (2 * tp + fp + fn), 6) if tp + fp + fn else None,
            "mean_matched_iou": round(float(sum(overlaps) / tp), 6) if tp else None}


def evaluate(directory, min_area=8, *, classifier=classify, transform=None, algorithm="dominant_rgb_4_connected"):
    manifest, annotations = read_verified(directory)
    root = Path(directory)
    rows = []
    totals = {label: [0, 0, 0, []] for label in PALETTE}
    for annotation in annotations:
        pixels = decode_frame((root / annotation["file"]).read_bytes())
        if transform is not None:
            pixels = transform(pixels)
        detections = detect(pixels, min_area, classifier=classifier)
        truth = annotation["objects"]
        pairs = match(detections, truth)
        for label, values in totals.items():
            overlaps = [score for i, _, score in pairs if detections[i].label == label]
            count = len(overlaps)
            values[0] += count
            values[1] += sum(d.label == label for d in detections) - count
            values[2] += sum(t["label"] == label for t in truth) - count
            values[3].extend(overlaps)
        rows.append({"frame": annotation["frame"],
                     "detections": [d.to_dict() for d in detections],
                     "matches": [{"detection_index": i, "object_id": truth[j]["object_id"],
                                  "iou": round(float(score), 6)} for i, j, score in pairs],
                     "metrics": metrics(len(pairs), len(detections)-len(pairs),
                                        len(truth)-len(pairs), [score for _, _, score in pairs])})
    pooled = [sum(v[i] for v in totals.values()) for i in range(3)]
    return {"schema_version": 1, "synthetic_only": True, "seed": manifest["seed"],
            "frame_count": manifest["frames"], "algorithm": algorithm,
            "min_area": min_area, "iou_threshold": 0.5,
            "overall": metrics(*pooled, [score for v in totals.values() for score in v[3]]),
            "by_class": {label: metrics(*v) for label, v in sorted(totals.items())},
            "frames": rows}
