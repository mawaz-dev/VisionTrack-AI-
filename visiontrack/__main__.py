import argparse
import json
from pathlib import Path
from visiontrack.dataset import export_dataset, read_verified


def main(argv=None):
    parser = argparse.ArgumentParser(description="VisionTrack synthetic vision research")
    commands = parser.add_subparsers(dest="command", required=True)
    gen = commands.add_parser("generate")
    gen.add_argument("directory")
    gen.add_argument("--seed", type=int, default=2026)
    gen.add_argument("--frames", type=int, default=48)
    verify = commands.add_parser("verify")
    verify.add_argument("directory")
    detection = commands.add_parser("detect", help="Detect objects and evaluate against synthetic truth")
    detection.add_argument("directory")
    detection.add_argument("--min-area", type=int, default=8)
    detection.add_argument("--output", help="Write report to a fresh JSON file")
    tracking = commands.add_parser("track", help="Track detected objects and count observed crossings")
    tracking.add_argument("directory")
    tracking.add_argument("--min-area", type=int, default=8)
    tracking.add_argument("--max-distance", type=int, default=16)
    tracking.add_argument("--max-missed", type=int, default=2)
    tracking.add_argument("--line-x", type=int, default=64)
    tracking.add_argument("--output", help="Write report to a fresh JSON file")
    encode = commands.add_parser("encode-video", help="Encode verified synthetic frames losslessly")
    encode.add_argument("directory")
    encode.add_argument("video")
    video = commands.add_parser("track-video", help="Detect and track a bounded offline video")
    video.add_argument("video")
    video.add_argument("--min-area", type=int, default=8)
    video.add_argument("--max-distance", type=int, default=16)
    video.add_argument("--max-missed", type=int, default=2)
    video.add_argument("--line-x", type=int, default=64)
    video.add_argument("--output", help="Write report to a fresh JSON file")
    for command in (tracking, video):
        command.add_argument("--model", help="Optional trained RGB JSON model")
    train = commands.add_parser("train-model", help="Fit a supervised RGB centroid classifier")
    train.add_argument("directory")
    train.add_argument("model")
    held = commands.add_parser("evaluate-model", help="Compare fixed and learned detectors on held-out seed")
    held.add_argument("directory")
    held.add_argument("model")
    held.add_argument("--min-area", type=int, default=8)
    held.add_argument("--output", help="Write evaluation to a fresh JSON file")
    score = commands.add_parser("evaluate-tracking", help="Compare track identities, count errors and stress cases")
    score.add_argument("directory")
    score.add_argument("--model", help="Optional trained model from a different seed")
    score.add_argument("--line-x", type=int, default=64)
    score.add_argument("--output", help="Write evaluation to a fresh JSON file")
    record = commands.add_parser("record-run", help="Store a verified synthetic experiment in SQLite")
    record.add_argument("directory")
    record.add_argument("database")
    record.add_argument("--model")
    record.add_argument("--min-area", type=int, default=8)
    record.add_argument("--max-distance", type=int, default=16)
    record.add_argument("--max-missed", type=int, default=2)
    record.add_argument("--line-x", type=int, default=64)
    api = commands.add_parser("serve", help="Serve read-only analytics on local loopback")
    api.add_argument("database")
    api.add_argument("--port", type=int, default=8765)
    api.add_argument("--container", action="store_true", help="Bind within an isolated container; publish only to host loopback")
    zones = commands.add_parser("analyze-zones", help="Evaluate occupancy and observed zone visits")
    zones.add_argument("directory")
    zones.add_argument("--zone", nargs=5, action="append", metavar=("NAME", "X1", "Y1", "X2", "Y2"))
    zones.add_argument("--min-area", type=int, default=8)
    zones.add_argument("--max-distance", type=int, default=16)
    zones.add_argument("--max-missed", type=int, default=2)
    zones.add_argument("--output", help="Write zone report to a fresh JSON file")
    bench = commands.add_parser("benchmark-cpp", help="Verify and benchmark the C++17 detector")
    bench.add_argument("directory")
    bench.add_argument("--min-area", type=int, default=8)
    bench.add_argument("--repeats", type=int, default=3)
    bench.add_argument("--output", help="Write benchmark to a fresh JSON file")
    demo = commands.add_parser("demo", help="Build and verify a complete synthetic experiment bundle")
    demo.add_argument("directory")
    demo.add_argument("--seed", type=int, default=2026)
    demo.add_argument("--frames", type=int, default=48)
    demo.add_argument("--skip-native", action="store_true", help="Omit the optional C++ benchmark")
    verify_demo = commands.add_parser("verify-demo", help="Verify a generated demo bundle's hashes")
    verify_demo.add_argument("directory")
    study = commands.add_parser("research", help="Run a matched synthetic brightness ablation")
    study.add_argument("directory", help="Fresh output directory")
    study.add_argument("--seeds", type=int, nargs="+", default=[2027, 2028, 2029])
    study.add_argument("--gains", type=int, nargs="+", default=[40, 60, 80, 100])
    study.add_argument("--frames", type=int, default=24)
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            result = export_dataset(args.directory, args.seed, args.frames)
        elif args.command == "demo":
            from visiontrack.demo import build_demo
            result = build_demo(args.directory, args.seed, args.frames, include_native=not args.skip_native)
        elif args.command == "research":
            from visiontrack.research import save_study
            result = save_study(args.directory, args.seeds, args.gains, args.frames)
        elif args.command == "verify-demo":
            from visiontrack.demo import verify_demo
            result = verify_demo(args.directory)
        elif args.command == "verify":
            result, _ = read_verified(args.directory)
        elif args.command == "encode-video":
            from visiontrack.video import encode_video
            result = encode_video(args.directory, args.video)
        elif args.command == "serve":
            import sqlite3
            from visiontrack.api import serve
            try:
                serve(args.database, args.port, container=args.container)
            except sqlite3.Error as exc:
                raise ValueError("Could not open experiment database") from exc
            return
        elif args.command == "record-run":
            import sqlite3
            from visiontrack.storage import record_run
            from visiontrack.model import read_model
            try:
                result = record_run(args.database, args.directory,
                                    model=read_model(args.model) if args.model else None,
                                    min_area=args.min_area, max_distance=args.max_distance,
                                    max_missed=args.max_missed, line_x=args.line_x)
            except sqlite3.Error as exc:
                raise ValueError("Could not store experiment in SQLite") from exc
        elif args.command == "train-model":
            from visiontrack.model import write_model
            result = write_model(args.directory, args.model)
        else:
            if args.command == "benchmark-cpp":
                from visiontrack.benchmark import benchmark
                result = benchmark(args.directory, args.min_area, args.repeats)
            elif args.command == "analyze-zones":
                from visiontrack.zones import analyze_zones, parse_zones
                result = analyze_zones(args.directory, parse_zones(args.zone), min_area=args.min_area,
                                       max_distance=args.max_distance, max_missed=args.max_missed)
            elif args.command == "evaluate-model":
                from visiontrack.model import evaluate_holdout, read_model
                result = evaluate_holdout(args.directory, read_model(args.model), args.min_area)
            elif args.command == "evaluate-tracking":
                from visiontrack.evaluation import evaluate_tracking
                from visiontrack.model import read_model
                result = evaluate_tracking(args.directory, read_model(args.model) if args.model else None, args.line_x)
            elif args.command == "detect":
                from visiontrack.detection import evaluate
                result = evaluate(args.directory, args.min_area)
            else:
                options = {}
                model = None
                if args.model:
                    from visiontrack.model import classifier, read_model
                    model = read_model(args.model)
                    options["classifier"] = classifier(model)
                if args.command == "track-video":
                    from visiontrack.video import track_video
                    result = track_video(args.video, args.min_area, args.max_distance,
                                         args.max_missed, args.line_x, **options)
                else:
                    from visiontrack.tracking import track_dataset
                    result = track_dataset(args.directory, args.min_area, args.max_distance,
                                           args.max_missed, args.line_x, **options)
                if model:
                    result["detector"] = {"algorithm": model["model"]["algorithm"],
                                          "model_sha256": model["sha256"]}
            if args.output:
                with Path(args.output).open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
        print(json.dumps(result, indent=2, sort_keys=True))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
