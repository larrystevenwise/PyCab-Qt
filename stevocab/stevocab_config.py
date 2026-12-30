"""Persistent StevoCab settings (read at PyCab startup in a later phase)."""

import configparser
import os
from pathlib import Path
import tempfile

CONFIG_PATH = Path.home() / ".config" / "stevocab" / "stevocab.ini"
DEFAULT_THROTTLE_MODE = "ramp"
THROTTLE_MODES = frozenset({"ramp", "absolute"})


def read_throttle_mode(path: Path = CONFIG_PATH) -> str:
    """Return configured mode; safely default to ramp if absent or invalid."""
    config = configparser.ConfigParser()
    try:
        with Path(path).open(encoding="utf-8") as stream:
            config.read_file(stream)
        mode = config.get("throttle", "mode", fallback=DEFAULT_THROTTLE_MODE).strip().lower()
    except (OSError, configparser.Error):
        return DEFAULT_THROTTLE_MODE
    return mode if mode in THROTTLE_MODES else DEFAULT_THROTTLE_MODE


def write_throttle_mode(mode: str, path: Path = CONFIG_PATH) -> None:
    """Validate and atomically save mode, preserving unrelated INI settings."""
    if mode not in THROTTLE_MODES:
        raise ValueError(f"Invalid throttle mode: {mode!r}")

    path = Path(path)
    config = configparser.ConfigParser()
    if path.exists():
        with path.open(encoding="utf-8") as stream:
            config.read_file(stream)
    if not config.has_section("throttle"):
        config.add_section("throttle")
    config.set("throttle", "mode", mode)
    path.parent.mkdir(parents=True, exist_ok=True)

    tmp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent,
            prefix=".stevocab-", suffix=".tmp", delete=False
        ) as stream:
            tmp_name = stream.name
            config.write(stream)
        os.replace(tmp_name, path)
    finally:
        if tmp_name is not None and os.path.exists(tmp_name):
            os.unlink(tmp_name)
