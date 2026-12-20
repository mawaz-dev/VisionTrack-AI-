"""Canonical RGB frame sequences and reproducible object annotations."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import random
import shutil

WIDTH, HEIGHT = 128, 80
FPS = 12
MIN_FRAMES, MAX_FRAMES = 12, 120
PALETTE = {"red": (224, 55, 45), "green": (55, 218, 80), "blue": (50, 95, 230)}


@dataclass(frozen=True)
class Box:
    x1: int
    y1: int
    x2: int
    y2: int

    def __post_init__(self):
        if any(type(v) is not int for v in (self.x1, self.y1, self.x2, self.y2)):
            raise ValueError("Box coordinates must be integers")
        if not (0 <= self.x1 < self.x2 <= WIDTH and 0 <= self.y1 < self.y2 <= HEIGHT):
            raise ValueError("Box outside frame")

    def as_list(self):
        return [self.x1, self.y1, self.x2, self.y2]


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def validate_parameters(seed, frames):
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Seed must be an unsigned 32-bit integer")
    if type(frames) is not int or not MIN_FRAMES <= frames <= MAX_FRAMES:
        raise ValueError(f"Frame count must be in [{MIN_FRAMES},{MAX_FRAMES}]")


def scenes(seed=2026, frames=48):
    """Yield frame index, packed RGB bytes and exact visible object boxes."""
    validate_parameters(seed, frames)
    rng = random.Random(seed)
    # Four independent lanes mean every target has a fully visible box.
    specs = []
    for i, label in enumerate(("red", "green", "red", "blue")):
        width, height = rng.randint(10, 16), rng.randint(9, 13)
        left = rng.randint(3, 12)
        right = WIDTH - width - rng.randint(3, 12)
        start, end = (left, right) if i % 2 == 0 else (right, left)
        y = 3 + 19 * i
        specs.append((i + 1, label, width, height, start, end, y))
    for frame in range(frames):
        # Bounded neutral texture: no saturated target colors in the background.
        pixels = bytearray(WIDTH * HEIGHT * 3)
        for y in range(HEIGHT):
            for x in range(WIDTH):
                shade = 22 + (x * 3 + y * 5 + frame + seed) % 19
                offset = 3 * (y * WIDTH + x)
                pixels[offset:offset + 3] = bytes((shade, shade, shade))
        objects = []
        for ident, label, width, height, start, end, y in specs:
            x = start + (end - start) * frame // (frames - 1)
            y += (frame // 4 + ident) % 3
            box = Box(x, y, x + width, y + height)
            color = bytes(PALETTE[label]) * width
            for row in range(box.y1, box.y2):
                begin = 3 * (row * WIDTH + box.x1)
                pixels[begin:begin + 3 * width] = color
            objects.append({"object_id": ident, "label": label, "box": box.as_list()})
        yield frame, bytes(pixels), objects


HEADER = f"P6\n{WIDTH} {HEIGHT}\n255\n".encode("ascii")


def encode_frame(pixels):
    if len(pixels) != WIDTH * HEIGHT * 3:
        raise ValueError("Invalid RGB frame size")
    return HEADER + pixels


def decode_frame(data):
    if not data.startswith(HEADER) or len(data) != len(HEADER) + WIDTH * HEIGHT * 3:
        raise ValueError("Expected a canonical VisionTrack P6 RGB frame")
    return data[len(HEADER):]


def dataset_bytes(seed=2026, frames=48):
    files = {}
    annotations = []
    for index, pixels, objects in scenes(seed, frames):
        name = f"frame-{index:04d}.ppm"
        files[name] = encode_frame(pixels)
        annotations.append({"frame": index, "file": name, "objects": objects})
    files["annotations.json"] = canonical(annotations)
    files["manifest.json"] = canonical({
        "schema_version": 1, "synthetic_only": True, "seed": seed, "frames": frames,
        "width": WIDTH, "height": HEIGHT, "fps": FPS, "box_format": "xyxy_half_open",
        "files": {name: {"sha256": sha256(content).hexdigest(), "bytes": len(content)}
                  for name, content in sorted(files.items())},
    })
    return files


def export_dataset(output, seed=2026, frames=48):
    files = dataset_bytes(seed, frames)
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    try:
        for name, content in files.items():
            (root / name).write_bytes(content)
    except BaseException:
        shutil.rmtree(root)
        raise
    return json.loads(files["manifest.json"])


def read_verified(directory):
    root = Path(directory)
    manifest = root / "manifest.json"
    if root.is_symlink() or manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size > 100_000:
        raise ValueError("Invalid dataset manifest")
    data = json.loads(manifest.read_bytes())
    if not isinstance(data, dict):
        raise ValueError("Expected manifest object")
    expected = dataset_bytes(data.get("seed"), data.get("frames"))
    if {p.name for p in root.iterdir()} != set(expected):
        raise ValueError("Unexpected or missing dataset files")
    for name, content in expected.items():
        path = root / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size != len(content) or path.read_bytes() != content:
            raise ValueError(f"Dataset replay mismatch: {name}")
    return data, json.loads(expected["annotations.json"])
