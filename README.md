# VisionTrack AI

An experimental computer vision and video analytics project for detecting, tracking and counting non-person objects in reproducible synthetic scenes. The initial development stages use generated geometric objects, not real surveillance footage or identifying information.

## Roadmap

1. Deterministic synthetic frames and validated ground truth.
2. Color-component detection with measured accuracy.
3. Temporal tracking and line-crossing counts.
4. Video input and frame decoding.
5. Model-based detection adapter.
6. Tracking evaluation.
7. SQLite event and metric storage.
8. Analytics API.
9. Interactive dashboard.
10. Zone and count analytics.
11. C++ processing benchmark.
12. End-to-end demo and real generated media.
13. Container deployment.
14. Reproducible research report.
15. Audited source distribution.

The project is a research prototype, not a production monitoring or safety system.

## Patch 01 — Reproducible synthetic data

Python 3.12, standard library only:

```sh
python -m unittest discover -s tests -v
python -m visiontrack generate artifacts/demo --seed 2026 --frames 48
python -m visiontrack verify artifacts/demo
```

Generate into a fresh directory. Each scene contains four moving
non-person geometric objects and exact ground truth. The manifest and
all frame bytes are independently replayed from the seed, with SHA-256
evidence. See [dataset contract](docs/dataset.md) and
[development progress](docs/progress.md).

## Patch 02 — Pixel-driven detection and evaluation

```sh
python -m visiontrack detect artifacts/demo --output artifacts/detection.json
```

The detector uses dominant-channel RGB classification and 4-connected
components without using ground-truth IDs. The evaluator performs
class-aware one-to-one IoU matching and reports precision, recall, F1,
and per-frame evidence. On the default synthetic 48-frame scene,
192/192 visible instances are matched with IoU 1.0. This measured result
is specific to idealized, separated color rectangles, not unseen real
images. See [detection method and limitations](docs/detection.md).

## Patch 03 — Temporal tracking and directional counting

```sh
python -m visiontrack track artifacts/demo --output artifacts/tracking.json
```

Same-class centroid association assigns persistent IDs, tolerates bounded
misses and records observed line-crossing events. The default controlled
demo yields four persistent tracks and two crossings in each direction.
See [tracking assumptions and limitations](docs/tracking.md).

![Actual four-frame tracking replay with computed IDs and cumulative line counts](docs/media/tracking-preview.png)

[Preview provenance and reproduction instructions](docs/media/tracking-preview.md).
The image is an actual output rendered from generated frames, not a mockup.

## Patch 04 — Bounded offline video input and replay

```sh
python -m visiontrack encode-video artifacts/demo artifacts/synthetic-replay.mkv
python -m visiontrack track-video artifacts/synthetic-replay.mkv --output artifacts/video-tracking.json
```

Requires FFmpeg/FFprobe. Generate a losslessly encoded local synthetic
video and run the same pixel detector/tracker on decoded frames. The
pipeline independently checks exact RGB round-trip and tracking parity.
Download the playable clip from the CI artifact. [Video input limits](docs/video.md).

## Patch 05 — Learned RGB model and held-out evaluation

```sh
python -m visiontrack generate artifacts/train --seed 2026 --frames 12
python -m visiontrack generate artifacts/holdout --seed 2027 --frames 24
python -m visiontrack train-model artifacts/train artifacts/model.json
python -m visiontrack evaluate-model artifacts/holdout artifacts/model.json --output artifacts/model-evaluation.json
python -m visiontrack track artifacts/holdout --model artifacts/model.json
```

Train and serialize a lightweight supervised nearest-centroid model,
evaluate on a different synthetic seed, and optionally use the trained
model in both dataset and video tracking. On the known 60% brightness
stress, the learned model matches 96/96 instances while the fixed
threshold baseline matches 0/96; both match 96/96 on clean synthetic
frames. This is not a YOLO benchmark or real-world accuracy claim.
[Model specification and limitations](docs/model.md).

## Patch 06 — Tracking identity and counting evaluation

```sh
python -m visiontrack evaluate-tracking artifacts/holdout --model artifacts/model.json --output artifacts/tracking-evaluation.json
```

Evaluate per-frame matches, FP/FN, ID switches, fragmentations, MOTA,
global identity assignment, IDF1 and directional count errors. The
controlled benchmark demonstrates why perfect detection does not imply
perfect tracking: the deliberately strict centroid gate retains 96/96
detections but creates 92 identity switches and only 0.041667 IDF1.
The normal gate yields IDF1 1.0 on the controlled holdout.
[Evaluation definitions, measured scenarios and limitations](docs/evaluation.md).

## Patch 07 — SQLite experiment storage

```sh
python -m visiontrack record-run artifacts/holdout artifacts/visiontrack.sqlite
python -m visiontrack record-run artifacts/holdout artifacts/visiontrack.sqlite --max-distance 1
```

Store verified synthetic runs, frame-level counts, observed crossing events and
identity metrics transactionally. Repeating identical evidence is idempotent.
[Storage contract](docs/storage.md).

## Patch 08 — Local analytics API

```sh
python -m visiontrack serve artifacts/visiontrack.sqlite --port 8765
# In a second terminal:
curl http://127.0.0.1:8765/api/runs
```

Browse run summaries, detailed frame and crossing evidence and scalar metrics
through a bounded, read-only JSON API on the local machine.
[API contract](docs/api.md).

## Patch 09 — Interactive experiment dashboard

Open **http://127.0.0.1:8765/** while the local server is running. Select
or page through recorded runs, inspect identity accuracy and directional
count errors, view the cumulative crossing chart and exact frame/event tables,
or export the selected run's events as CSV. The responsive UI uses plain
HTML, CSS, JavaScript and Canvas without external dependencies.
[Dashboard guide](docs/dashboard.md).

## Patch 10 — Zone occupancy and visit analytics

```sh
python -m visiontrack analyze-zones artifacts/demo --zone center 40 0 88 80 --zone full 0 0 128 80 --output artifacts/zones.json
```

Compute per-frame occupancy, class breakdowns, observed entry/exit events and
visit lengths. Compare counts with independently supplied synthetic ground-truth
identities. [Zone definitions and limitations](docs/zones.md).

## Patch 11 — C++17 processing benchmark

```sh
python -m visiontrack benchmark-cpp artifacts/demo --repeats 5 --output artifacts/native-benchmark.json
```

An independently implemented C++17 dominant-channel, four-connected detector
must match every Python class, bounding box and component area before a timing
result is reported. Requires g++ or clang++. Compare measured in-memory detector
loops, not end-to-end video throughput. [Benchmark methodology](docs/benchmark.md).

## Patch 12 — Reproducible end-to-end demo

```sh
python -m pip install -r requirements-media.txt
python -m visiontrack demo artifacts/complete-demo --seed 2026 --frames 48
python -m visiontrack verify-demo artifacts/complete-demo
python -m visiontrack serve artifacts/complete-demo/experiments.sqlite
```

The demo builds separate training and held-out datasets, evaluates the detector,
model, identities and zone counts, verifies lossless video parity, persists two
tracker configurations, checks the API, and measures native detector parity.
It creates a hash-indexed bundle with a real annotated PNG and MP4 replay.
Use `--skip-native` if no C++17 compiler is installed.

![Actual annotated synthetic frame from the generated demo](docs/media/demo-preview.png)

[Watch the generated 4-second annotated demo (MP4)](docs/media/demo-replay.mp4) ·
[Reproduction guide and media provenance](docs/demo.md).

## Patch 13 — Local container deployment

```sh
docker compose up --build -d
python scripts/container_smoke.py
docker compose down
```

A non-root read-only service publishes the sample dashboard only to
http://127.0.0.1:8765/ and includes two reproducible synthetic runs.
[Deployment, security boundaries and smoke test](docs/deployment.md).

## Patch 14 — Reproducible research study

```sh
python -m visiontrack research artifacts/research
```

Compare the fixed and learned detectors across three held-out scene seeds
and four brightness levels. Pooled F1, IDF1, MOTA and crossing count error
are backed by per-sequence counts and dataset/model hashes.
[Methodology](docs/research.md) · [Measured results](docs/research-results.md).

## Patch 15 — VisionTrack AI 1.0.0 source release

```sh
python scripts/source_release.py build dist/visiontrack-ai-1.0.0.zip
python scripts/source_release.py verify dist/visiontrack-ai-1.0.0.zip --against-source
```

Build the deterministic source ZIP and verify its exact file inventory and
SHA-256 evidence. CI publishes the audited archive as a workflow artifact.
[Release and standalone verification guide](docs/release.md).
