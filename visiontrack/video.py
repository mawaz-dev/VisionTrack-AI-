"""Bounded offline RGB video input using FFmpeg/FFprobe (no network sources)."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from visiontrack.dataset import WIDTH, HEIGHT, FPS, MAX_FRAMES, decode_frame, read_verified
from visiontrack.detection import detect, classify
from visiontrack.tracking import Tracker

FRAME_BYTES = WIDTH * HEIGHT * 3
MAX_VIDEO_BYTES = 20_000_000
TIMEOUT = 30
ALLOWED_CODECS = {"ffv1", "h264", "mpeg4", "vp8", "vp9", "av1"}


def executable(name):
    command = shutil.which(name)
    if not command:
        raise ValueError(f"Install {name} to use local video input")
    return command


def invoke(name, arguments, *, data=None):
    try:
        return subprocess.run([executable(name), *arguments], input=data, capture_output=True,
                              check=True, timeout=TIMEOUT).stdout
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"{name} could not process the bounded local video") from exc


def video_path(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= MAX_VIDEO_BYTES:
        raise ValueError("Expected a regular local video file no larger than 20 MB")
    if path.suffix.lower() not in (".mkv", ".mp4", ".avi", ".webm"):
        raise ValueError("Supported local video suffixes: .mkv, .mp4, .avi, .webm")
    return path.resolve()


def probe(path):
    path = video_path(path)
    value = json.loads(invoke("ffprobe", [
        "-v", "error", "-protocol_whitelist", "file,pipe", "-probesize", "1048576",
        "-analyzeduration", "2000000", "-select_streams", "v",
        "-show_entries", "stream=codec_name,width,height,avg_frame_rate", "-of", "json", str(path),
    ]))
    streams = value.get("streams", [])
    if len(streams) != 1:
        raise ValueError("Expected exactly one video stream")
    stream = streams[0]
    if (stream.get("codec_name") not in ALLOWED_CODECS
            or (stream.get("width"), stream.get("height")) != (WIDTH, HEIGHT)):
        raise ValueError(f"Expected supported codec and {WIDTH}x{HEIGHT} video")
    try:
        fps = Fraction(stream.get("avg_frame_rate", "0/1"))
    except (ValueError, ZeroDivisionError, TypeError) as exc:
        raise ValueError("Invalid video frame rate") from exc
    if not 0 < fps <= 60:
        raise ValueError("Video frame rate must be within (0, 60]")
    return {"codec": stream["codec_name"], "width": WIDTH, "height": HEIGHT,
            "fps": str(fps)}


def decode_video(path):
    path = video_path(path)
    # Validate a narrow, known decoder contract before reading pixels.
    metadata = probe(path)
    raw = invoke("ffmpeg", [
        "-v", "error", "-xerror", "-nostdin", "-protocol_whitelist", "file,pipe",
        "-threads", "1", "-i", str(path), "-map", "0:v:0", "-an", "-sn", "-dn",
        "-frames:v", str(MAX_FRAMES + 1), "-fps_mode", "passthrough",
        "-threads", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1",
    ])
    if not raw or len(raw) % FRAME_BYTES:
        raise ValueError("Incomplete RGB frame")
    count = len(raw) // FRAME_BYTES
    if count > MAX_FRAMES:
        raise ValueError(f"Video exceeds {MAX_FRAMES} frames")
    frames = tuple(raw[i:i + FRAME_BYTES] for i in range(0, len(raw), FRAME_BYTES))
    return {**metadata, "frames": count, "sha256": sha256(path.read_bytes()).hexdigest()}, frames


def encode_video(directory, output):
    """Create lossless FFV1 Matroska video from verified synthetic frames."""
    _, rows = read_verified(directory)
    output = Path(output)
    if output.suffix.lower() != ".mkv":
        raise ValueError("Lossless encoder output must end in .mkv")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    raw = b"".join(decode_frame((Path(directory) / row["file"]).read_bytes()) for row in rows)
    with tempfile.TemporaryDirectory() as tmp:
        staged = Path(tmp) / "replay.mkv"
        invoke("ffmpeg", ["-v", "error", "-xerror", "-nostdin", "-f", "rawvideo",
                          "-pixel_format", "rgb24", "-video_size", f"{WIDTH}x{HEIGHT}",
                          "-framerate", str(FPS), "-i", "pipe:0", "-an", "-map_metadata", "-1",
                          "-c:v", "ffv1", "-level", "3", "-pix_fmt", "bgr0", "-threads", "1",
                          "-f", "matroska", str(staged)], data=raw)
        metadata, decoded = decode_video(staged)
        if b"".join(decoded) != raw:
            raise ValueError("Lossless video replay did not reproduce the original RGB bytes")
        with output.open("xb") as stream:
            stream.write(staged.read_bytes())
    return metadata


def track_video(path, min_area=8, max_distance=16, max_missed=2, line_x=WIDTH // 2, *, classifier=classify):
    """Use frame pixels, not synthetic annotation files, to obtain observed tracks."""
    metadata, frames = decode_video(path)
    tracker = Tracker(max_distance, max_missed, line_x)
    rows = [tracker.step(index, detect(pixels, min_area, classifier=classifier)) for index, pixels in enumerate(frames)]
    return {"schema_version": 1, "video": metadata, "source": "offline_local_video",
            "algorithm": "class_aware_greedy_nearest_centroid",
            "parameters": {"min_area": min_area, "max_distance": max_distance,
                           "max_missed": max_missed, "line_x": line_x},
            "tracks_created": tracker.next_id - 1, "counts": dict(tracker.counts),
            "frames": rows}
