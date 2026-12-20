"""Train a small nearest-centroid RGB model using only verified labeled scenes."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re

from visiontrack.dataset import WIDTH, HEIGHT, PALETTE, canonical, decode_frame, read_verified
from visiontrack.detection import classify, evaluate

LABELS = ("background", *sorted(PALETTE))
GAINS = (60, 80, 100)
ALGORITHM = "learned_rgb_nearest_centroid_4_connected"


def scaled(pixels, percent):
    if type(percent) is not int or not 1 <= percent <= 100:
        raise ValueError("Brightness percent must be in [1,100]")
    table = bytes(i * percent // 100 for i in range(256))
    return pixels.translate(table)


def distance(a, b):
    return sum((i-j)**2 for i, j in zip(a, b))


def fit(directory):
    manifest, annotations = read_verified(directory)
    root = Path(directory)
    histograms = {label: Counter() for label in LABELS}
    # Training uses labels to build pixel masks. Inference never reads a mask.
    for annotation in annotations:
        pixels = decode_frame((root / annotation["file"]).read_bytes())
        mask = ["background"] * (WIDTH * HEIGHT)
        for obj in annotation["objects"]:
            x1, y1, x2, y2 = obj["box"]
            for y in range(y1, y2):
                mask[y*WIDTH+x1:y*WIDTH+x2] = [obj["label"]] * (x2-x1)
        for i, label in enumerate(mask):
            rgb = pixels[3*i:3*i+3]
            for gain in GAINS:
                histograms[label][tuple(c*gain//100 for c in rgb)] += 1

    classes = {}
    for label, histogram in histograms.items():
        count = sum(histogram.values())
        if not count:
            raise ValueError("Every class needs training samples")
        # Integer nearest mean; the radius is the farthest observed augmented
        # sample plus a fixed 16^2 squared-distance allowance.
        centroid = [(sum(rgb[k]*n for rgb, n in histogram.items()) + count//2)//count
                    for k in range(3)]
        radius = max(distance(rgb, centroid) for rgb in histogram) + 256
        classes[label] = {"centroid": centroid, "radius_squared": radius, "samples": count}
    model = {"schema_version": 1, "algorithm": ALGORITHM,
             "synthetic_only": True, "gains_percent": list(GAINS),
             "training": {"seed": manifest["seed"], "frames": manifest["frames"],
                          "manifest_sha256": sha256((root/"manifest.json").read_bytes()).hexdigest()},
             "classes": classes}
    return {"model": model, "sha256": sha256(canonical(model)).hexdigest()}


def validate(envelope):
    if not isinstance(envelope, dict) or set(envelope) != {"model", "sha256"}:
        raise ValueError("Invalid model envelope")
    model = envelope["model"]
    if not isinstance(model, dict) or set(model) != {"schema_version","algorithm","synthetic_only","gains_percent","training","classes"}:
        raise ValueError("Invalid model fields")
    if (type(model["schema_version"]) is not int or model["schema_version"] != 1
            or model["algorithm"] != ALGORITHM or model["synthetic_only"] is not True
            or model["gains_percent"] != list(GAINS)):
        raise ValueError("Unsupported model contract")
    training = model["training"]
    if (not isinstance(training, dict) or set(training) != {"seed","frames","manifest_sha256"}
            or type(training["seed"]) is not int or not 0 <= training["seed"] < 2**32
            or type(training["frames"]) is not int or not 12 <= training["frames"] <= 120
            or not isinstance(training["manifest_sha256"], str)
            or not re.fullmatch("[0-9a-f]{64}", training["manifest_sha256"])):
        raise ValueError("Invalid model training provenance")
    classes = model["classes"]
    if not isinstance(classes, dict) or set(classes) != set(LABELS):
        raise ValueError("Invalid learned classes")
    total = 0
    for row in classes.values():
        if not isinstance(row, dict) or set(row) != {"centroid","radius_squared","samples"}:
            raise ValueError("Invalid learned class fields")
        center, radius, samples = row["centroid"], row["radius_squared"], row["samples"]
        if (not isinstance(center, list) or len(center) != 3 or any(type(v) is not int or not 0 <= v <= 255 for v in center)
                or type(radius) is not int or not 256 <= radius <= 3*255**2 + 256
                or type(samples) is not int or not 1 <= samples <= WIDTH*HEIGHT*120*len(GAINS)):
            raise ValueError("Invalid learned class parameters")
        total += samples
    if total != WIDTH*HEIGHT*training["frames"]*len(GAINS):
        raise ValueError("Training sample count mismatch")
    if envelope["sha256"] != sha256(canonical(model)).hexdigest():
        raise ValueError("Model digest mismatch")
    return model


def write_model(directory, output):
    envelope = fit(directory)
    validate(envelope)
    with Path(output).open("xb") as stream:
        stream.write(canonical(envelope))
    return envelope


def read_model(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 16384:
        raise ValueError("Expected a small regular JSON model file")
    envelope = json.loads(path.read_bytes())
    validate(envelope)
    if canonical(envelope) != path.read_bytes():
        raise ValueError("Model must use canonical encoding")
    return envelope


def classifier(envelope):
    model = validate(envelope)
    rows = tuple((label, tuple(model["classes"][label]["centroid"]),
                  model["classes"][label]["radius_squared"]) for label in LABELS)

    @lru_cache(maxsize=4096)
    def predict(r, g, b):
        rgb = (r, g, b)
        dist, label, radius = min((distance(rgb, center), label, radius)
                                  for label, center, radius in rows)
        return label if label != "background" and dist <= radius else None

    return predict


def evaluate_holdout(directory, envelope, min_area=8):
    model = validate(envelope)
    manifest, _ = read_verified(directory)
    if manifest["seed"] == model["training"]["seed"]:
        raise ValueError("Held-out evaluation requires a different synthetic seed")
    predicted = classifier(envelope)
    result = {"schema_version": 1, "synthetic_only": True, "model_sha256": envelope["sha256"],
              "training_seed": model["training"]["seed"], "holdout_seed": manifest["seed"],
              "brightness_stress_percent": 60, "studies": {}}
    for name, transform in (("clean", None), ("dimmed", lambda p: scaled(p, 60))):
        result["studies"][name] = {
            "threshold": evaluate(directory, min_area, classifier=classify, transform=transform),
            "learned": evaluate(directory, min_area, classifier=predicted,
                                transform=transform, algorithm=ALGORITHM),
        }
    return result
