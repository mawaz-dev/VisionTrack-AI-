# Reproducible end-to-end experiment

Run the demo from the root of the repository using Python 3.12, Pillow 13.0.0
(`requirements-media.txt`), FFmpeg with libx264/FFV1 support, and FFprobe.
Use a C++17 compiler for the optional native benchmark.

```sh
python -m visiontrack demo artifacts/complete-demo --seed 2026 --frames 48
python -m visiontrack verify-demo artifacts/complete-demo
python -m visiontrack serve artifacts/complete-demo/experiments.sqlite
```

The fresh output directory contains:

- Exact training and held-out RGB datasets and fitted model.
- Detection, identity, held-out model and zone analytics JSON reports.
- Lossless local replay and a verified parity report.
- SQLite experiment database and actual detailed API response.
- Optional native parity/benchmark report (timing samples vary).
- Annotated PNG and playable H.264 MP4 showing actual detected IDs, the
  center-zone boundary, observed occupancy and line crossings.
- `bundle.json`: SHA-256 and byte sizes for every artifact except itself.

Verify checks every artifact against the manifest, rejects changed or added
files, and detects corruption; hashes do not prove authenticity against a
party able to replace the entire bundle. Output directories must be new.
The demo is limited to 12–48 frames to bound annotation memory and runtime.
All footage is generated geometric data; the annotated replay is for viewing
and does not feed back into the detector. Visit the local dashboard to compare
the default and intentionally strict tracker runs.

## Committed media provenance

The repository preview and replay are outputs of the command above using seed
2026, 48 frames, 12 fps and the default tracker configuration. The PNG is the
25th frame (index 24); the four-second MP4 shows the whole generated replay.
The reviewed run matched 192 synthetic observations, scored IDF1 = 1.0,
counted two crossings in each direction and had zone occupancy MAE = 0.0.
These results apply only to this controlled scene.

- `docs/media/demo-preview.png` SHA-256: `df1c28b82f67095f1b8dc4af452f8bf009342dce3697dd839c71072041782fb7`
- `docs/media/demo-replay.mp4` SHA-256: `80e50e5658adca9578ba78799f09357ebbc9eb4dc912330a3c19314d8d12864e`

Exact PNG and compressed video bytes may differ with font, Pillow and FFmpeg
versions; these hashes pin the reviewed media, not all future renders.
