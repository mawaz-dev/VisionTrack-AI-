"""Compile and verify a native detector, then measure the in-memory detection loops."""
import json
from pathlib import Path
import shutil
import statistics
import subprocess
import tempfile
from time import perf_counter_ns

from visiontrack.dataset import WIDTH, HEIGHT, MAX_FRAMES, decode_frame, read_verified
from visiontrack.detection import detect

SOURCE = Path(__file__).resolve().parents[1] / "native" / "detector.cpp"
FLAGS = ("-std=c++17", "-O3", "-Wall", "-Wextra", "-Werror", "-pedantic")
FRAME_BYTES = WIDTH * HEIGHT * 3


def find_compiler():
    return shutil.which("g++") or shutil.which("clang++")


def invoke(command, *, data=None, timeout=60):
    try:
        return subprocess.run(command, input=data, capture_output=True, check=True,
                              timeout=timeout).stdout
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        message = getattr(exc, "stderr", b"") or b""
        if isinstance(message, bytes):
            message = message.decode("utf-8", "replace")
        raise ValueError("Native benchmark command failed: " + message[-1000:]) from exc


def compile_detector(binary):
    compiler = find_compiler()
    if not compiler:
        raise ValueError("Install a C++17 compiler (g++ or clang++)")
    invoke([compiler, *FLAGS, str(SOURCE), "-o", str(binary)])
    version = invoke([compiler, "--version"]).decode("utf-8", "replace").splitlines()[0]
    return version


def validate_config(min_area, repeats):
    if type(min_area) is not int or not 1 <= min_area <= WIDTH*HEIGHT:
        raise ValueError("Invalid minimum area")
    if type(repeats) is not int or not 1 <= repeats <= 10:
        raise ValueError("Repeats must be in [1,10]")


def run_native(binary, frames, min_area=8, repeats=3):
    validate_config(min_area, repeats)
    if not 1 <= len(frames) <= MAX_FRAMES or any(len(frame) != FRAME_BYTES for frame in frames):
        raise ValueError("Expected bounded complete RGB frames")
    output = invoke([str(Path(binary).resolve()), str(min_area), str(repeats)], data=b"".join(frames))
    result = json.loads(output)
    times = result["elapsed_ns"]
    if len(times) != repeats or any(type(t) is not int or t <= 0 for t in times):
        raise ValueError("Invalid native timing sample")
    return result


def benchmark(directory, min_area=8, repeats=3):
    validate_config(min_area, repeats)
    manifest, annotations = read_verified(directory)
    frames = tuple(decode_frame((Path(directory)/row["file"]).read_bytes()) for row in annotations)
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "detector"
        compiler = compile_detector(binary)
        native = run_native(binary, frames, min_area, repeats)
    python_timings = []
    for _ in range(repeats):
        start = perf_counter_ns()
        python_rows = [detect(frame, min_area) for frame in frames]
        python_timings.append(perf_counter_ns()-start)
    expected = [[d.to_dict() for d in row] for row in python_rows]
    if native["frames"] != expected:
        raise ValueError("Native detector differs from Python: refusing to report speedup")
    python_ns = statistics.median(python_timings)
    native_ns = statistics.median(native["elapsed_ns"])
    return {"schema_version": 1, "synthetic_only": True, "seed": manifest["seed"],
            "frame_count": len(frames), "min_area": min_area, "repeats": repeats,
            "compiler": compiler, "compiler_flags": list(FLAGS), "exact_output_parity": True,
            "detections": sum(map(len, expected)),
            "scope": "in_memory_classification_components_and_sort_only",
            "python_elapsed_ns": python_timings, "native_elapsed_ns": native["elapsed_ns"],
            "python_median_ms": round(python_ns/1e6, 6), "native_median_ms": round(native_ns/1e6, 6),
            "python_to_native_ratio": round(python_ns/native_ns, 3),
            "python_frames_per_second": round(len(frames)*1e9/python_ns, 2),
            "native_frames_per_second": round(len(frames)*1e9/native_ns, 2)}
