# Development progress

- Patch 01: deterministic synthetic RGB sequences, exact ground-truth
  boxes and persistent IDs, canonical manifest, full byte replay,
  validated CLI, independent pixel/annotation tests and CI.
- Patch 02: pixel-only color detection, connected components, exact IoU, one-to-one matching, per-frame and per-class metrics, CLI and CI measurement.
- Patch 03: deterministic geometric tracking, persistent object IDs, missed-frame expiry, directional crossing events, runnable CLI, regression tests and actual annotated preview.
- Patch 04: lossless FFV1 video encoder, bounded offline FFmpeg decoding, pixel and tracking parity checks, playable CI artifact.
- Patch 05: learned RGB centroid classifier, safe canonical model format, disjoint-seed brightness stress evaluation, optional model-backed dataset and video tracking.
- Patch 06: class-aware frame matching, global identity assignment, ID switches, fragmentations, MOTA and IDF1, independent crossing count reconciliation and stress-scenario benchmark.
- Patch 07: transactional, idempotent SQLite persistence for verified synthetic experiments, frames, events and identity metrics.
- Patch 08: bounded read-only loopback JSON API with paginated summaries and detailed experiment evidence, validated requests and HTTP tests.
- Patch 09: responsive browser dashboard with paged run selection, identity KPIs, cumulative count chart, truth reconciliation, frame and event tables and CSV export.
- Patch 10: half-open zone membership, class occupancy, observed entries and exits, censored visits, truth reconciliation and stress tests.
- Patch 11: independent C++17 detector, exact component parity, bounded raw inputs and reproducible in-memory timing study.
- Patch 12: end-to-end synthetic experiment bundle, verified video parity, persisted experiments, native benchmark, real annotated PNG/MP4, and SHA-256 inventory verification.
- Patch 13: local restricted container deployment, built-in sample runs, health check, HTTP smoke and explicit binding regression test.
- Patch 14: matched multi-seed brightness ablation with pooled detection, identity and directional count metrics, reproducible evidence and research report.
- Patch 15: VisionTrack AI 1.0.0 deterministic source archive, explicit allowlist, SHA-256 inventory, tamper tests and extracted-source CI smoke.
- Roadmap complete: research prototype; no production or real-scene claim.
