# Temporal tracks and observed directional events

The tracker receives detected boxes, class and component area only.
For each chronological frame it constructs same-class centroid-distance
candidates and greedily assigns the lowest squared distance to an unused
track/detection pair; ties use increasing track ID and sorted detection
index. Coordinates are doubled integers so half-pixel centers are exact.
The distance gate is 16 pixels per elapsed frame by default. Unmatched
detections receive new monotonically increasing IDs; unmatched tracks can
survive up to two missing frames, without hallucinated boxes.

The vertical counting line defaults to x=64. A track must move from one
observed nonzero side to the other in contiguous observations; a center
exactly on the line preserves the preceding side. A reacquisition after a
miss resets the side rather than inventing a crossing. Counts describe
observed crossing events, not unique objects. Repeated back-and-forth
crossings can legitimately produce multiple events.

On the default 48-frame controlled sequence, four IDs are created and
two events occur in each direction. Tests check ID continuity against
independent synthetic annotations, direction, line touch, class gating,
one-to-one assignment and bounded track expiry. This simple greedy
baseline can switch IDs in crowded/crossing scenes, and it does not infer
occluded motion. Formal association metrics are a later milestone.
