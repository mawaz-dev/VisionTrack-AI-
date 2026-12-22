# C++ detector parity and benchmark

The C++17 implementation in `native/detector.cpp` independently classifies
packed 128×80 RGB frames and computes four-connected components, respecting the
same threshold, minimum component area, half-open box format and lexicographic
sorting as Python. It consumes only bounded raw RGB from stdin (1–120 whole
frames), never filenames or annotations.

`benchmark-cpp` verifies the synthetic dataset, compiles the native source with
the reported compiler and flags, preloads RGB bytes and performs the selected
number of repeated detection passes in both languages. All boxes, class labels
and areas must be exactly equal. Only then are all timing samples, medians,
frames per second and the Python-to-native elapsed-time ratio emitted.

The measured region includes pixel classification, component search, result
construction and sorting. Compilation, dataset replay, subprocess I/O, JSON
serialization, model inference, tracking, and video decoding are outside the
timed region. Results depend on hardware, toolchain and system load; do not
interpret them as end-to-end video throughput or a guarantee on other machines.
Tests include isolated diagonal components, color-threshold boundaries, frame
edges, empty/full frames, minimum areas and invalid raw streams.
