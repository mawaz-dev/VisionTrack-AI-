# Preview provenance

The committed preview is an actual render of four frames (0, 16, 32, 47)
of the seed-2026 48-frame synthetic dataset using the implemented pixel
detector, tracker and line counts. The RGB texture and colored rectangles
are generated data; white borders, IDs and count labels are calculated
by the tracker, not invented or drawn from ground truth.

Renderer: `scripts/render_tracking.py`, Pillow 13.0.0, 1100 × 860 PNG.
SHA-256: `68f820edf60bcc1a925eefb6af9df2020b30c084ebd5fd6c60158e173e8c8d96`.

Reproduce from the repository root:

```sh
python -m visiontrack generate artifacts/demo --seed 2026 --frames 48
python -m pip install -r requirements-media.txt
python scripts/render_tracking.py artifacts/demo artifacts/tracking-preview.png
```

Text rasterization may differ across versions. The committed capture is
pinned and verified by a test, while the tracking metrics are replayed
independently.
