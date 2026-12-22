from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from visiontrack.benchmark import benchmark, compile_detector, find_compiler, run_native, validate_config
from visiontrack.dataset import WIDTH, HEIGHT, export_dataset, scenes
from visiontrack.detection import detect


@unittest.skipUnless(find_compiler(), "C++17 compiler unavailable")
class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.binary = cls.root / "detector"
        compile_detector(cls.binary)

    def test_equal_components_for_multiple_seeds_and_thresholds(self):
        frames = [next(scenes(seed, 12))[1] for seed in (3, 2026, 2027)]
        for min_area in (1, 8, 150, 10240):
            native = run_native(self.binary, frames, min_area, 2)
            self.assertEqual(native["frames"], [[d.to_dict() for d in detect(f, min_area)] for f in frames])
            self.assertEqual(len(native["elapsed_ns"]), 2)

    def test_threshold_diagonal_and_edge_cases(self):
        frame = bytearray(WIDTH*HEIGHT*3)
        for x,y,color in [(0,0,(150,75,0)), (1,1,(150,75,0)), (2,1,(150,75,0)),
                          (127,79,(0,150,75)), (4,0,(149,0,0)), (5,0,(150,76,0))]:
            i = 3*(y*WIDTH+x)
            frame[i:i+3] = bytes(color)
        data = (bytes(frame), bytes([224,55,45])*(WIDTH*HEIGHT), bytes(len(frame)))
        native = run_native(self.binary, data, 1, 1)
        self.assertEqual(native["frames"], [[d.to_dict() for d in detect(f, 1)] for f in data])
        self.assertEqual(len(native["frames"][0]), 3)
        self.assertEqual(native["frames"][1][0]["area"], WIDTH*HEIGHT)

    def test_rejects_partial_and_overlong_stream(self):
        for data in (b"", b"x", bytes(WIDTH*HEIGHT*3*121)):
            result = subprocess.run([self.binary, "8", "1"], input=data, capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 2)
        result = subprocess.run([self.binary, "8", "11"], capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 2)

    def test_benchmark_report(self):
        data = self.root / "dataset"
        export_dataset(data, 2026, 12)
        report = benchmark(data, repeats=2)
        self.assertTrue(report["exact_output_parity"])
        self.assertEqual(report["detections"], 48)
        self.assertGreater(report["python_to_native_ratio"], 0)
        self.assertEqual(len(report["native_elapsed_ns"]), 2)


class BenchmarkConfigTests(unittest.TestCase):
    def test_rejects_invalid_repeats_and_area(self):
        for area, repeats in ((0,1),(10241,1),(8,0),(8,11),(8,True)):
            with self.assertRaises(ValueError):
                validate_config(area,repeats)
