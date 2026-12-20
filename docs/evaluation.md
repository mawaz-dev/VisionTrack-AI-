# Tracking and identity evaluation

Match predicted and ground-truth boxes frame-by-frame by class and IoU ≥
0.5 using the existing deterministic maximum-cardinality matching.
Record every association, false positive and missed visible object. For a
ground-truth ID, using a different predicted ID than its most recent
matched observation is counted as an identity switch, even after a gap.
A matched observation after a gap between matches also counts as a
fragmentation. The fixture contains continuously visible truth objects;
this convention is not a general occlusion protocol.

MOTA = 1 − (FP + FN + ID switches) / truth observations. Mean matched IoU
describes localization among matches only. For identity metrics, build
weights from the number of selected per-frame associations between each
predicted and ground-truth ID. Solve the exact maximum-weight one-to-one
assignment globally using bitmask dynamic programming over at most eight
truth IDs. IDTP is the total weight of that assignment, IDFP = predicted
observations − IDTP, and IDFN = truth observations − IDTP.
IDF1 = 2 IDTP / (2 IDTP + IDFP + IDFN). Undefined denominators are null.
This is the project's selected-match identity metric; it is not an
official MOTChallenge scorer and may differ when frames have ambiguous
overlapping candidates. Directional count errors compare observed event
totals with independently computed ground-truth event totals; they do
not establish exact event-timing correspondence.

## Actual reproducible comparison

Training: seed 2026, 12 frames. Holdout: seed 2027, 24 frames, four
non-overlapping targets (96 truth observations). Expected crossing totals:
two left-to-right and two right-to-left. The known brightness stress
is 60% and was included in model training augmentation.

| Scenario | TP | FP | FN | ID switches | MOTA | IDF1 | L→R / R→L |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Clean, default 16 px gate | 96 | 0 | 0 | 0 | 1.000000 | 1.000000 | 2 / 2 |
| Clean, deliberately strict 1 px gate | 96 | 0 | 0 | 92 | 0.041667 | 0.041667 | 0 / 0 |
| Dimmed, fixed threshold | 0 | 0 | 96 | 0 | 0.000000 | 0.000000 | 0 / 0 |
| Dimmed, learned RGB model | 96 | 0 | 0 | 0 | 1.000000 | 1.000000 | 2 / 2 |

The strict-gate example shows why detection accuracy alone is not a
tracking accuracy guarantee: every object is detected but IDs are
repeatedly recreated. The learned model restores the controlled dimmed
case; neither result justifies any real-world performance claim.

```sh
python -m visiontrack generate artifacts/train --seed 2026 --frames 12
python -m visiontrack generate artifacts/holdout --seed 2027 --frames 24
python -m visiontrack train-model artifacts/train artifacts/model.json
python -m visiontrack evaluate-tracking artifacts/holdout --model artifacts/model.json --output artifacts/tracking-evaluation.json
```

The evaluation JSON includes every selected match, global identity
mapping, switches, fragmentation markers and crossing-event records.
CI verifies the measured benchmark and publishes the JSON artifact.
