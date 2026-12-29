#!/usr/bin/env python3
"""Package StevoCab source as a Base64 Makeself snapshot."""

import argparse
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path


EXTENSIONS = {
    ".py", ".sh", ".bash", ".service", ".md",
    ".txt", ".json", ".yaml", ".yml", ".ini",
    ".toml", ".png"
}


def git_revision(source):
    """Return short Git commit hash, with dirty suffix if needed."""

    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=source,
            text=True,
            stderr=subprocess.DEVNULL
        ).strip()

        status = subprocess.check_output(
            ["git", "status", "--porcelain", "--untracked-files=all"],
            cwd=source,
            text=True,
            stderr=subprocess.DEVNULL
        ).strip()

        if status:
            commit += "-dirty"

        return commit

    except (subprocess.CalledProcessError, FileNotFoundError):
        return "nogit"


def main():
    ap = argparse.ArgumentParser(description=__doc__)

    ap.add_argument(
        "--source",
        type=Path,
        default=Path(__file__).resolve().parent
    )

    ap.add_argument(
        "--output",
        type=Path,
        default=None
    )

    args = ap.parse_args()

    source = args.source.resolve()

    if not source.is_dir():
        ap.error(f"Source directory not found: {source}")

    if not shutil.which("makeself"):
        ap.error("Install makeself: sudo apt install makeself")

    revision = git_revision(source)

    output = (
        args.output.resolve()
        if args.output
        else Path.home() / f"stevocab-{revision}.sh"
    )

    if output == source or source in output.parents:
        ap.error("Output must be outside source directory")

    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(
        prefix="stevocab-snapshot-"
    ) as tmp:

        stage = Path(tmp) / "stevocab"
        stage.mkdir()

        count = 0

        for file in sorted(source.rglob("*")):

            if not file.is_file() or file.is_symlink():
                continue

            rel = file.relative_to(source)

            if any(
                p.startswith(".") or
                p in {"__pycache__", "venv", "node_modules"}
                for p in rel.parts
            ):
                continue

            if (
                file.suffix.lower() not in EXTENSIONS
                and file.name != "Makefile"
            ):
                continue

            dest = stage / rel
            dest.parent.mkdir(parents=True, exist_ok=True)

            shutil.copy2(file, dest)
            count += 1

        if not count:
            ap.error("No matching source files")

        subprocess.run(
            [
                "makeself",
                "--base64",
                "--notemp",
                str(stage),
                str(output),
                f"StevoCab source snapshot {revision}"
            ],
            check=True
        )

    payload = output.read_bytes()

    print(f"Git revision: {revision}")
    print(f"Packaged files: {count}")
    print(f"Snapshot: {output}")
    print(f"SHA256: {hashlib.sha256(payload).hexdigest()}")


if __name__ == "__main__":
    main()
