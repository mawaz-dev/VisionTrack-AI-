# Experiment dashboard

From a repository checkout:

```sh
mkdir -p artifacts
python -m visiontrack generate artifacts/demo --seed 2026 --frames 24
python -m visiontrack record-run artifacts/demo artifacts/visiontrack.sqlite
python -m visiontrack record-run artifacts/demo artifacts/visiontrack.sqlite --max-distance 1
python -m visiontrack serve artifacts/visiontrack.sqlite
```

Visit http://127.0.0.1:8765/ and compare the two configurations using the
run selector. The strict centroid gate intentionally fragments identities;
a lower IDF1 is not evidence that the detector missed those objects.
The exact frame-count table provides an accessible alternative to the
cumulative Canvas chart. The crossing table can be exported to CSV.

The browser reads only the local JSON endpoints; it does not use external
libraries, remote requests, camera access or personal data. It handles
empty databases, missing data and failed API requests with visible feedback.
