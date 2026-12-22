"""Reproduce an entire synthetic experiment and export actual annotated media."""
from hashlib import sha256
import json
from pathlib import Path
import shutil

from visiontrack.api import route
from visiontrack.benchmark import benchmark
from visiontrack.dataset import FPS, HEIGHT, WIDTH, canonical, decode_frame, export_dataset, validate_parameters
from visiontrack.detection import evaluate
from visiontrack.evaluation import evaluate_tracking
from visiontrack.model import evaluate_holdout, write_model
from visiontrack.storage import record_run
from visiontrack.tracking import track_dataset
from visiontrack.video import encode_video, invoke, track_video
from visiontrack.zones import DEFAULT_ZONES, analyze_zones

CANVAS = (640, 448)
SCALE = 4
ORIGIN = (64, 65)


def render_media(directory, tracking, zones, preview, video):
    """Draw actual predicted boxes and observed counts on generated RGB frames."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:
        raise ValueError("Install requirements-media.txt to generate demo media") from exc
    if Path(preview).exists() or Path(video).exists():
        raise FileExistsError("Demo media output already exists")
    font = ImageFont.load_default(size=15)
    small = ImageFont.load_default(size=12)
    heading = ImageFont.load_default(size=23)
    frames = []
    zone = DEFAULT_ZONES[0]
    zx1, zy1, zx2, zy2 = zone.box.as_list()
    ox, oy = ORIGIN
    for row in tracking["frames"]:
        idx = row["frame"]
        pixels = decode_frame((Path(directory)/f"frame-{idx:04d}.ppm").read_bytes())
        base = Image.frombytes("RGB", (WIDTH, HEIGHT), pixels).resize(
            (WIDTH*SCALE, HEIGHT*SCALE), Image.Resampling.NEAREST)
        canvas = Image.new("RGB", CANVAS, "#0d1725")
        canvas.paste(base, ORIGIN)
        draw = ImageDraw.Draw(canvas)
        draw.text((18, 10), "VISIONTRACK  /  SYNTHETIC REPLAY", font=heading, fill="#e9f2fc")
        draw.text((18, 40), f"Seed {tracking['seed']}  |  frame {idx+1:02d}/{tracking['frame_count']:02d}  |  {FPS} fps",
                  font=small, fill="#a9bfd4")
        draw.rectangle((ox+zx1*SCALE, oy+zy1*SCALE, ox+zx2*SCALE-1, oy+zy2*SCALE-1),
                       outline="#55dcd0", width=2)
        draw.text((ox+zx1*SCALE+4, oy+4), "CENTER ZONE", font=small, fill="#55dcd0", stroke_width=2, stroke_fill="#0d1725")
        line = ox + tracking["parameters"]["line_x"]*SCALE
        for y in range(oy, oy+HEIGHT*SCALE, 12):
            draw.line((line, y, line, min(y+6, oy+HEIGHT*SCALE-1)), fill="#ffffff", width=1)
        for track in row["tracks"]:
            x1, y1, x2, y2 = track["box"]
            left, top = ox+x1*SCALE, oy+y1*SCALE
            draw.rectangle((left, top, ox+x2*SCALE-1, oy+y2*SCALE-1), outline="#ffffff", width=2)
            draw.text((left+3, top+3), f"ID {track['track_id']}", font=small,
                      fill="#ffffff", stroke_width=2, stroke_fill="#142132")
        counts = row["cumulative_counts"]
        occupancy = zones["zones"]["center"]["observed"]["occupancy"][idx]["count"]
        draw.text((18, 394), f"ZONE OCCUPANCY  {occupancy}      L-to-R  {counts['left_to_right']}      R-to-L  {counts['right_to_left']}",
                  fill="#55dcd0", font=font)
        draw.text((18, 423), "Detected synthetic geometry · no real camera footage or personal data",
                  font=small, fill="#a9bfd4")
        if idx == tracking["frame_count"] // 2:
            with Path(preview).open("xb") as stream:
                canvas.save(stream, format="PNG", optimize=True)
        frames.append(canvas.tobytes())
    # Annotated media is view-only; it is intentionally not used as detector input.
    invoke("ffmpeg", ["-v", "error", "-xerror", "-nostdin", "-f", "rawvideo",
                      "-pix_fmt", "rgb24", "-s", f"{CANVAS[0]}x{CANVAS[1]}",
                      "-r", str(FPS), "-i", "pipe:0", "-an", "-c:v", "libx264",
                      "-threads", "1", "-preset", "medium", "-crf", "26", "-pix_fmt", "yuv420p",
                      "-movflags", "+faststart", "-n", str(Path(video).resolve())], data=b"".join(frames))
    metadata = json.loads(invoke("ffprobe", ["-v", "error", "-select_streams", "v:0", "-count_frames",
                                            "-show_entries", "stream=codec_name,width,height,nb_read_frames",
                                            "-of", "json", str(Path(video).resolve())]))
    stream = metadata["streams"][0]
    if (stream["codec_name"] != "h264" or (stream["width"], stream["height"]) != CANVAS
            or int(stream["nb_read_frames"]) != len(frames)):
        raise ValueError("Annotated video metadata does not match the rendered frames")
    return {"width": CANVAS[0], "height": CANVAS[1], "frames": len(frames), "fps": FPS, "codec": "h264"}


def write_json(path, content):
    with Path(path).open("xb") as stream:
        stream.write(canonical(content))


def inventory(root):
    root = Path(root)
    files = {}
    paths = []
    for path in root.rglob("*"):
        if len(paths) >= 200:
            raise ValueError("Demo bundle has too many paths")
        paths.append(path)
    for path in sorted(paths):
        if path.is_symlink():
            raise ValueError("Demo bundle must not contain symlinks")
        if path.is_file() and path != root/"bundle.json":
            if path.stat().st_size > 30_000_000:
                raise ValueError("Demo artifact exceeds bounded file size")
            data = path.read_bytes()
            files[path.relative_to(root).as_posix()] = {"bytes": len(data), "sha256": sha256(data).hexdigest()}
    return files


def verify_demo(directory):
    root = Path(directory)
    manifest = root/"bundle.json"
    if root.is_symlink() or manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size > 200_000:
        raise ValueError("Expected a bounded demo manifest")
    report = json.loads(manifest.read_bytes())
    if not isinstance(report, dict) or report.get("schema_version") != 1 or report.get("synthetic_only") is not True:
        raise ValueError("Unsupported demo manifest")
    if inventory(root) != report.get("files"):
        raise ValueError("Demo bundle file inventory or hashes differ")
    return report


def build_demo(directory, seed=2026, frames=48, *, include_native=True):
    validate_parameters(seed, frames)
    if frames > 48:
        raise ValueError("Media demo supports 12–48 frames")
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=False)
    try:
        training, holdout = root/"train", root/"scene"
        export_dataset(training, (seed+1) % 2**32, 12)
        export_dataset(holdout, seed, frames)
        model = write_model(training, root/"model.json")
        detection = evaluate(holdout)
        model_report = evaluate_holdout(holdout, model)
        tracking = track_dataset(holdout)
        scoring = evaluate_tracking(holdout, model)
        zones = analyze_zones(holdout)
        for name, report in (("detection", detection), ("model-evaluation", model_report),
                             ("tracking", tracking), ("tracking-evaluation", scoring), ("zones", zones)):
            write_json(root/(name+".json"), report)
        encode_video(holdout, root/"replay.mkv")
        replay = track_video(root/"replay.mkv")
        if replay["frames"] != tracking["frames"] or replay["counts"] != tracking["counts"]:
            raise ValueError("Video tracking did not match the verified dataset")
        write_json(root/"video-tracking.json", replay)
        database = root/"experiments.sqlite"
        default = record_run(database, holdout)
        strict = record_run(database, holdout, max_distance=1)
        status, details = route(database, "/api/runs/"+default["run_id"])
        page_status, page = route(database, "/api/runs")
        if status != 200 or page_status != 200 or len(page["runs"]) != 2:
            raise ValueError("Demo storage and analytics API did not reconcile")
        if (details["metrics"]["idf1"] != scoring["studies"]["clean_default"]["metrics"]["idf1"]
                or len(details["events"]) != sum(tracking["counts"].values())):
            raise ValueError("Saved metrics and crossing events did not reconcile")
        write_json(root/"api-response.json", details)
        if include_native:
            native = benchmark(holdout)
            write_json(root/"native-benchmark.json", native)
        media = render_media(holdout, tracking, zones, root/"preview.png", root/"annotated.mp4")
        report = {"schema_version": 1, "synthetic_only": True, "seed": seed, "frame_count": frames,
                  "training_seed": (seed+1) % 2**32, "video_tracking_parity": True,
                  "native_benchmark_included": include_native,
                  "runs": {"default": default["run_id"], "strict": strict["run_id"]},
                  "summary": {"matched_instances": detection["overall"]["tp"],
                              "idf1": details["metrics"]["idf1"], "counts": tracking["counts"],
                              "zone_occupancy_mae": zones["zones"]["center"]["evaluation"]["occupancy_mae"]},
                  "annotated_media": media, "files": inventory(root)}
        write_json(root/"bundle.json", report)
        return verify_demo(root)
    except BaseException:
        shutil.rmtree(root)
        raise
