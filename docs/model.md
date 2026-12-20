# Trainable RGB detector

The first learned detector is a supervised nearest-centroid color classifier,
not YOLO, a neural network, or a pretrained general-purpose vision model.
Training replays verified frames and uses annotation boxes to assign each
pixel to background or one of the three object classes. Each class histogram
includes RGB gains of 60%, 80%, and 100%. The integer rounded class means
and maximum observed squared-distance radius (plus 256) are learned from
those samples. Inference selects the nearest centroid, rejects background or
out-of-radius pixels and uses the existing connected-component detector.
No annotations enter inference or the tracker.

The small canonical JSON model records schema, training seed/frame count,
verified manifest SHA-256, sample counts, class centroids and radii. Loading
validates field types, bounds, sample totals, encoding and digest. It does
not deserialize executable objects. The digest is integrity evidence,
not a trusted signature. Keep the input training dataset for replay.

```sh
python -m visiontrack generate artifacts/train --seed 2026 --frames 12
python -m visiontrack generate artifacts/holdout --seed 2027 --frames 24
python -m visiontrack train-model artifacts/train artifacts/model.json
python -m visiontrack evaluate-model artifacts/holdout artifacts/model.json --output artifacts/model-evaluation.json
python -m visiontrack track artifacts/holdout --model artifacts/model.json
python -m visiontrack track-video artifacts/synthetic-replay.mkv --model artifacts/model.json
```

The held-out evaluation forbids the training seed and compares both
detectors on the same 24-frame scene: original RGB and a known 60%
brightness stress included in the training augmentation. In the seeded
benchmark, both achieved 96/96 matches on clean data. On the dimmed
variant the fixed thresholds found 0/96, while the learned classifier
found 96/96 with no false positives. This is a controlled synthetic
demonstration of learning brightness-tolerant color boundaries, not
evidence of inference on unseen natural images, cameras, or object classes.
