# Development progress

- Patch 01: deterministic synthetic RGB sequences, exact ground-truth
  boxes and persistent IDs, canonical manifest, full byte replay,
  validated CLI, independent pixel/annotation tests and CI.
- Patch 02: pixel-only color detection, connected components, exact IoU, one-to-one matching, per-frame and per-class metrics, CLI and CI measurement.
- Patch 03: deterministic geometric tracking, persistent object IDs, missed-frame expiry, directional crossing events, runnable CLI, regression tests and actual annotated preview.
- Patch 04: lossless FFV1 video encoder, bounded offline FFmpeg decoding, pixel and tracking parity checks, playable CI artifact.
- Patch 05: learned RGB centroid classifier, safe canonical model format, disjoint-seed brightness stress evaluation, optional model-backed dataset and video tracking.
- Next: formal identity and tracking evaluation.
