# VisionTrack AI 1.0.0 — verified source distribution

A local research prototype for synthetic non-person object detection, tracking,
and counting. This is a source archive, not a packaged binary or cloud service.

```sh
python scripts/source_release.py build dist/visiontrack-ai-1.0.0.zip
python scripts/source_release.py verify dist/visiontrack-ai-1.0.0.zip --against-source
```

The allowlist in `release-files.txt` selects source, documentation, tests, CI
configuration, native C++ detector and generated demo media. It excludes the
working Git directory, temporary data, caches, local databases and credentials.
ZIP members have sorted source paths, fixed timestamps and file permissions,
with no compression variability. The embedded canonical SHA-256 inventory lists
each member's byte count and digest. Verification rejects extra or missing
members, duplicates, unsafe paths, symlink entries and unbounded inputs.
`--against-source` additionally compares every archived file with your trusted
checkout. The returned SHA-256 identifies the resulting ZIP; the embedded
inventory does not authenticate the author or protect against an attacker who
can replace both files and inventory.

Extract only a verified archive into an empty directory, then run:

```sh
cd VisionTrack-AI-1.0.0
python -m unittest discover -s tests -v
python -m visiontrack generate artifacts/demo --frames 24
python -m visiontrack record-run artifacts/demo artifacts/experiments.sqlite
python -m visiontrack serve artifacts/experiments.sqlite
```

For optional demo media install the requirements described in the README.
CI builds the source distribution twice, compares the archives, audits
against its checkout, extracts the verified archive and runs a standalone
dataset smoke test. It uploads the resulting ZIP and reports its digest.
The versioned release is a research milestone rather than production readiness.
Real-scene generalization, authentication, calibration and operational safety
are outside the current evaluation.
