"""Matched-seed brightness ablation for synthetic object tracking."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from visiontrack.dataset import canonical, export_dataset, read_verified, validate_parameters
from visiontrack.detection import classify
from visiontrack.evaluation import ratio, score_sequence, truth_crossings
from visiontrack.model import classifier, fit, scaled
from visiontrack.tracking import track_dataset

DEFAULT_SEEDS = (2027, 2028, 2029)
DEFAULT_GAINS = (40, 60, 80, 100)
TRAINING_SEED = 2026
COUNTS = ("truth_observations", "tp", "fp", "fn", "idtp", "idfp", "idfn",
          "id_switches", "fragmentations", "count_error")


def aggregate(rows):
    """Pool raw sequence counts; do not average rounded sequence ratios."""
    groups = defaultdict(list)
    for row in rows:
        groups[(row["gain_percent"], row["detector"])].append(row)
    output = []
    for (gain, detector), group in sorted(groups.items()):
        sums = {key: sum(row[key] for row in group) for key in COUNTS}
        output.append({
            "gain_percent": gain, "detector": detector, "sequences": len(group),
            **sums,
            "detection_f1": ratio(2*sums["tp"], 2*sums["tp"]+sums["fp"]+sums["fn"]),
            "idf1": ratio(2*sums["idtp"], 2*sums["idtp"]+sums["idfp"]+sums["idfn"]),
            "mota": ratio(sums["truth_observations"]-sums["fp"]-sums["fn"]-sums["id_switches"],
                          sums["truth_observations"]),
        })
    return output


def run_study(seeds=DEFAULT_SEEDS, gains=DEFAULT_GAINS, frames=24):
    seeds, gains = tuple(seeds), tuple(gains)
    validate_parameters(TRAINING_SEED, frames)
    if not 2 <= len(seeds) <= 8 or len(set(seeds)) != len(seeds) or TRAINING_SEED in seeds:
        raise ValueError("Use 2–8 distinct holdout seeds excluding the training seed")
    for seed in seeds:
        validate_parameters(seed, frames)
    if not 1 <= len(gains) <= 8 or len(set(gains)) != len(gains):
        raise ValueError("Use 1–8 distinct brightness levels")
    for gain in gains:
        scaled(b"", gain)  # Validate using the inference transform contract.
    rows, manifests = [], {}
    with TemporaryDirectory(prefix="visiontrack-study-") as temp:
        root = Path(temp)
        export_dataset(root / "train", TRAINING_SEED, 12)
        model = fit(root / "train")
        detectors = (("threshold", classify), ("learned", classifier(model)))
        for seed in sorted(seeds):
            source = root / str(seed)
            export_dataset(source, seed, frames)
            _, truth = read_verified(source)
            manifests[str(seed)] = sha256((source / "manifest.json").read_bytes()).hexdigest()
            expected_events = truth_crossings(truth, 64)
            expected = {direction: sum(e["direction"] == direction for e in expected_events)
                        for direction in ("left_to_right", "right_to_left")}
            for gain in sorted(gains):
                for name, predict in detectors:
                    tracking = track_dataset(source, classifier=predict,
                                             transform=lambda pixels: scaled(pixels, gain))
                    metrics = score_sequence(truth, tracking["frames"])
                    error = sum(abs(tracking["counts"][d]-expected[d]) for d in expected)
                    rows.append({
                        "seed": seed, "gain_percent": gain, "detector": name,
                        **{key: metrics[key] for key in COUNTS if key != "count_error"},
                        "count_error": error, "observed_counts": tracking["counts"],
                        "expected_counts": expected, "idf1": metrics["idf1"], "mota": metrics["mota"],
                    })
    return {"schema_version": 1, "synthetic_only": True,
            "training_seed": TRAINING_SEED, "training_frames": 12,
            "model_sha256": model["sha256"], "holdout_frames": frames,
            "holdout_manifest_sha256": manifests, "gains_percent": sorted(gains),
            "tracker": {"min_area": 8, "max_distance": 16, "max_missed": 2, "line_x": 64},
            "matching_iou": 0.5, "rows": rows, "aggregates": aggregate(rows)}


def markdown(report):
    lines = [
        "# Matched brightness ablation — generated results",
        "",
        f"Training: seed {report['training_seed']}, {report['training_frames']} frames.",
        f"Holdout: seeds {', '.join(report['holdout_manifest_sha256'])}; "
        f"{report['holdout_frames']} frames per sequence.",
        f"Model SHA-256: `{report['model_sha256']}`.",
        "",
        "Metrics pool raw counts across independent sequences; identity assignment is per sequence.",
        "",
        "| Brightness | Detector | Sequences | TP | FP | FN | F1 | IDF1 | MOTA | Count error |",
        "|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in report["aggregates"]:
        lines.append("| " + " | ".join(str(row[key]) for key in
                     ("gain_percent", "detector", "sequences", "tp", "fp", "fn",
                      "detection_f1", "idf1", "mota", "count_error")) + " |")
    lines += ["", "Count error is summed absolute error over directions and sequences.",
              "The 60% and 80% conditions share training augmentation magnitudes; 40% does not.",
              "These are idealized synthetic rectangles; no claim about real images or statistical generalization.", ""]
    return "\n".join(lines)


def save_study(output, seeds=DEFAULT_SEEDS, gains=DEFAULT_GAINS, frames=24):
    root = Path(output)
    if root.exists():
        raise ValueError("Research output must be a fresh directory")
    report = run_study(seeds, gains, frames)
    root.mkdir(parents=True, exist_ok=False)
    (root / "results.json").write_bytes(canonical(report))
    (root / "results.md").write_text(markdown(report), encoding="utf-8")
    return report
