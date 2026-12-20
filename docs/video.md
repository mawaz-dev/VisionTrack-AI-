# Lossless synthetic video replay

Install FFmpeg and FFprobe (the command line programs). From the repository
root, use a verified generated dataset:

```sh
python -m visiontrack generate artifacts/demo --seed 2026 --frames 48
python -m visiontrack encode-video artifacts/demo artifacts/synthetic-replay.mkv
python -m visiontrack track-video artifacts/synthetic-replay.mkv --output artifacts/video-tracking.json
```

The encoder uses lossless FFV1 in a Matroska container at 12 fps and
compares decoded RGB bytes to the original sequence before creating the
requested output file. The decoder restricts input to regular local
files (20 MB maximum), supported codecs, exactly one video stream,
128 × 80 dimensions, positive frame rates up to 60 and at most 120 frames.
It invokes FFmpeg without a shell, disallows network protocols, drops
audio/subtitles and uses bounded time and output. No live cameras,
web streams or identifying information are needed. Use offline synthetic
non-person clips; this is not a general-purpose ingestion service.
Container bytes and SHA-256 may differ across encoder versions; exact
decoded pixels, not identical container bytes, are the reproducibility
contract.

Tracking reads actual decoded frames without synthetic annotations and
produces the same observed track IDs and crossing counts as the original
PPM pipeline for the lossless demo. Arbitrary lossy encodings can change
the colors and detections; no real-world accuracy is inferred. The CI
artifact includes a playable synthetic MKV and its tracking report.
