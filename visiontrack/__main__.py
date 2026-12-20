import argparse
import json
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
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            result = export_dataset(args.directory, args.seed, args.frames)
        else:
            result, _ = read_verified(args.directory)
        print(json.dumps(result, indent=2, sort_keys=True))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
