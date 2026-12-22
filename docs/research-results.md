# Matched brightness ablation — generated results

Training: seed 2026, 12 frames.
Holdout: seeds 2027, 2028, 2029; 24 frames per sequence.
Model SHA-256: `31a2ce40834d0846901467a6be5dc60c226b9b068ce89e0207bfda6ee866f934`.

Metrics pool raw counts across independent sequences; identity assignment is per sequence.

| Brightness | Detector | Sequences | TP | FP | FN | F1 | IDF1 | MOTA | Count error |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 40 | learned | 3 | 0 | 0 | 288 | 0.0 | 0.0 | 0.0 | 12 |
| 40 | threshold | 3 | 0 | 0 | 288 | 0.0 | 0.0 | 0.0 | 12 |
| 60 | learned | 3 | 288 | 0 | 0 | 1.0 | 1.0 | 1.0 | 0 |
| 60 | threshold | 3 | 0 | 0 | 288 | 0.0 | 0.0 | 0.0 | 12 |
| 80 | learned | 3 | 288 | 0 | 0 | 1.0 | 1.0 | 1.0 | 0 |
| 80 | threshold | 3 | 288 | 0 | 0 | 1.0 | 1.0 | 1.0 | 0 |
| 100 | learned | 3 | 288 | 0 | 0 | 1.0 | 1.0 | 1.0 | 0 |
| 100 | threshold | 3 | 288 | 0 | 0 | 1.0 | 1.0 | 1.0 | 0 |

Count error is summed absolute error over directions and sequences.
The 60% and 80% conditions share training augmentation magnitudes; 40% does not.
These are idealized synthetic rectangles; no claim about real images or statistical generalization.
