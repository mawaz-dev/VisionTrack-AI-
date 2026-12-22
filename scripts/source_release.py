"""Create and audit a deterministic, bounded VisionTrack source ZIP."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import stat
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.0.0"
PREFIX = f"VisionTrack-AI-{VERSION}/"
INVENTORY = "SOURCE-INVENTORY.json"
MAX_FILES = 200
MAX_FILE = 10 * 1024 * 1024
MAX_TOTAL = 50 * 1024 * 1024
SAFE_PATH = re.compile(r"[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*\Z")


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def safe_path(value):
    return (isinstance(value, str) and SAFE_PATH.fullmatch(value)
            and all(piece not in (".", "..") for piece in value.split("/"))
            and ".git" not in value.split("/"))


def list_paths(data):
    paths = data.decode("utf-8").splitlines()
    if (not 1 <= len(paths) <= MAX_FILES or paths != sorted(set(paths))
            or any(not safe_path(path) or path == INVENTORY for path in paths)
            or "release-files.txt" not in paths):
        raise ValueError("Invalid source allowlist")
    return paths


def source_bytes(root):
    root = Path(root)
    paths = list_paths((root / "release-files.txt").read_bytes())
    files = {}
    for name in paths:
        path = root
        for piece in PurePosixPath(name).parts:
            path = path / piece
            if path.is_symlink():
                raise ValueError(f"Symlink prohibited: {name}")
        if not path.is_file() or path.stat().st_size > MAX_FILE:
            raise ValueError(f"Missing or oversized source: {name}")
        files[name] = path.read_bytes()
    if sum(map(len, files.values())) > MAX_TOTAL:
        raise ValueError("Source distribution exceeds size limit")
    return files


def manifest(files):
    return {"version": VERSION, "format": 1,
            "files": [{"path": name, "bytes": len(data), "sha256": sha256(data).hexdigest()}
                      for name, data in sorted(files.items())]}


def write_entry(archive, name, data):
    info = ZipInfo(PREFIX + name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | 0o644) << 16
    info.compress_type = ZIP_STORED
    archive.writestr(info, data)


def build(output, root=ROOT):
    files = source_bytes(root)
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "x", compression=ZIP_STORED) as archive:
        for name, data in sorted(files.items()):
            write_entry(archive, name, data)
        write_entry(archive, INVENTORY, canonical(manifest(files)))
    return verify(path, root)


def verify(archive_path, root=None):
    path = Path(archive_path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_TOTAL + 1024*1024:
        raise ValueError("Expected a bounded regular ZIP source archive")
    with ZipFile(path) as archive:
        entries = archive.infolist()
        if not 2 <= len(entries) <= MAX_FILES + 1:
            raise ValueError("Unexpected ZIP entry count")
        if sum(item.file_size for item in entries) > MAX_TOTAL + 1024*1024:
            raise ValueError("Archive exceeds total size limit")
        files = {}
        for item in entries:
            if not item.filename.startswith(PREFIX):
                raise ValueError("Unexpected ZIP root")
            name = item.filename[len(PREFIX):]
            if (not safe_path(name) or name in files or item.is_dir()
                    or item.file_size > MAX_FILE or item.compress_type != ZIP_STORED
                    or item.flag_bits & 1 or stat.S_IFMT(item.external_attr >> 16) != stat.S_IFREG):
                raise ValueError("Unsafe or duplicate archive member")
            files[name] = archive.read(item)
        inventory = files.pop(INVENTORY, None)
        if inventory is None or "release-files.txt" not in files:
            raise ValueError("Missing source metadata")
        if sorted(files) != list_paths(files["release-files.txt"]):
            raise ValueError("Source inventory and allowlist differ")
        if inventory != canonical(manifest(files)):
            raise ValueError("Source digest inventory mismatch")
        if root is not None and files != source_bytes(root):
            raise ValueError("Archive does not match trusted source tree")
    return {"version": VERSION, "files": len(files), "sha256": sha256(path.read_bytes()).hexdigest(),
            "source_tree_matched": root is not None}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    package = commands.add_parser("build")
    package.add_argument("archive")
    audit = commands.add_parser("verify")
    audit.add_argument("archive")
    audit.add_argument("--against-source", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = build(args.archive) if args.command == "build" else verify(
            args.archive, ROOT if args.against_source else None)
        print(json.dumps(result, indent=2, sort_keys=True))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
