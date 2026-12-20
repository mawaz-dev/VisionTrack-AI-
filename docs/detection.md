# Controlled object detection baseline

The detector examines RGB byte triples only. It selects a color when its
dominant channel is at least 150 and exceeds both others by at least 75.
A four-neighbor flood fill groups pixels of the same class into separate
components; components smaller than the minimum area (8 pixels by default)
are discarded. Bounding boxes use the half-open pixel convention.

Evaluation matches detections and annotations of the same class with
intersection-over-union (IoU) ≥ 0.5. A deterministic augmenting-path
assignment maximizes match cardinality so one annotation cannot be counted
twice. Exact fractional IoUs guide matches; displayed scores round to six
decimals. Mean matched IoU is descriptive, not a maximum-weight assignment.

Reports contain pooled and class-level TP, FP, FN, precision, recall, F1,
mean matched IoU and frame-level detections/matches. Undefined denominators
produce null, not fabricated perfect scores. Each run replays the input
dataset before evaluation.

The default seed-2026 controlled scene has 192 visible object instances
and the threshold detector matches all 192 exactly. This is expected for
saturated, separated rectangles. It demonstrates correctness on a
known synthetic distribution, not general-purpose AI model accuracy.
A later model adapter can be measured separately.
