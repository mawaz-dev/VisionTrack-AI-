# Reproducible synthetic brightness study

Compare the fixed-threshold color detector with the learned RGB nearest-centroid
detector under matched conditions. The same held-out scene, tracker settings,
and brightness transform are used for both algorithms.

```sh
python -m visiontrack research artifacts/research
```

The default design uses 3 held-out seeds (2027–2029), 24 frames per seed,
4 brightness gains (40, 60, 80, 100%) and 2 detectors: 24 matched runs.
A single model is trained on 12 frames from seed 2026, deliberately excluded
from the holdout. The output contains individual sequence metrics, pooled
metrics, manifest hashes and the model hash, plus a readable Markdown table.
The default study has no wall-clock-dependent result fields. Compare repeated
runs using `cmp artifacts/research/results.json artifacts/research-repeat/results.json`.

Detection F1 pools TP/FP/FN, MOTA pools false positives, false negatives and
identity switches, and IDF1 pools per-sequence global identity counts. Count
error sums the absolute error in each crossing direction per sequence. Identity
matching uses the existing class-aware IoU >= 0.5 assignment. Neither algorithm
receives object identity or truth boxes at inference.

[Measured default results](research-results.md) and
[raw per-sequence evidence](research-results.json) were generated with the
command above. The controlled study is descriptive: seeds vary geometric
placement but share a palette and generator. Training already includes 60%,
80%, and 100% brightness; 40% is an extrapolation stress rather than a realistic
domain-shift benchmark. No significance, generalization, or live vision claims
are made. No people or real-world footage are included.

## Interpretation of measured default runs

At 60% brightness, the learned detector matched all 288 held-out observations
and both pooled F1 and IDF1 were 1.0, whereas the fixed detector matched none.
At 80% and 100%, both matched all observations. At 40%, neither detector matched
any; both lost all 12 expected crossings. This failure is an important limit:
the learned RGB centroid does not automatically extrapolate beyond the tested
training gain range.
