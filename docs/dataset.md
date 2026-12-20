# Synthetic sequence contract

The generator creates 128 × 80 packed RGB images at 12 frames per second
(12–120 frames). Four rectangular objects travel along separate horizontal
lanes; two share the red class. Dimensions and starting/ending positions
depend on the 32-bit seed. Neutral textured backgrounds and fully visible,
non-overlapping targets make this a controlled baseline, not real video.

The P6 PPM files have a fixed header and exact row-major RGB bytes.
Annotations record each frame index, filename and four visible objects
with class, stable ground-truth ID and half-open pixel box
[x1, y1, x2, y2). IDs are diagnostic truth, not available to detectors.
The canonical JSON manifest records seed, dimensions, FPS, files and
SHA-256 hashes. Verification regenerates every byte from the seed,
rejects non-regular, missing and unexpected files, and enforces bounds.

Synthetic data only: no human faces, biometrics, personal data, or
real-world accuracy claims. Later stages must evaluate limitations of
the controlled scene separately from detection and tracking errors.
