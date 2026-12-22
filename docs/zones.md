# Zone occupancy and visits

Zones are named half-open rectangles in the 128×80 frame; membership is
determined by an object's bounding-box center using doubled integer coordinates.
The default zone is center (40, 0, 88, 80). Up to eight unique zones may be
specified; overlapping zones are counted independently.

An entry or exit requires an adjacent observation of the same identity on
opposite sides of the zone boundary. A newly observed object already inside
starts a left-censored visit; a missing observation interrupts a visit rather
than inferring an exit. An active visit at the end is right-censored. A visit
is complete only if it has both observed entry and observed exit.

Visit time is the number of observed in-zone frames divided by the synthetic
12 fps sampling rate, not a sub-frame estimate of physical dwell time. The
mean complete-visit length excludes censored visits and is null if unavailable.
Object-frame counts must reconcile between the occupancy series and the sum
of all visit observations.

The report compares pixel-driven tracker evidence against the supplied truth
annotations for the same scene. Occupancy MAE, exact occupancy frames and
absolute entry/exit/complete-visit/object-frame errors are reported.
A strict association gate may preserve perfect occupancy but lose observed
transitions as identities fragment. All evidence is synthetic; these are
controlled experiments, not validated real-world monitoring metrics.
