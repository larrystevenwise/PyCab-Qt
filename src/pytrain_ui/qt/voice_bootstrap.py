"""Opt-in Mac voice startup shared by source and installed entry points."""

import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys


def asset_root():
    bundled = Path(__file__).resolve().parents[1] / "voice_assets" / platform.machine()
    cached = Path.home() / ".cache/pytrain-voice/mac-assets" / platform.machine()
    return bundled if (bundled / "assets.json").is_file() else cached


def verify_assets(root):
    root = Path(root).resolve()
    manifest = json.loads((root / "assets.json").read_text())
    if manifest.get("architecture") != platform.machine():
        raise ValueError("Voice assets do not match this Mac architecture")
    for name, digest in manifest["sha256"].items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("Mac voice asset verification failed: " + name)
    host = root / "PyCabVoice.app"
    subprocess.run(["codesign", "--verify", "--deep", "--strict", str(host)], check=True, capture_output=True)
    return host / "Contents/MacOS/PyCabVoice"


def launch_voice(args):
    if sys.platform != "darwin":
        raise ValueError("-voice currently requires macOS; Deck retains -voice-config")
    if any(option in args for option in ("-layout", "--layout", "-deck", "--deck")):
        raise ValueError("-voice requires the Mac Cab interface")
    if any(option in args for option in ("-voice-config", "--voice-config")):
        raise ValueError("Choose -voice or -voice-config, not both")
    try:
        import sounddevice  # noqa: F401
        from pytrain_mcp.mac_voice import python_library
    except ImportError:
        raise ValueError('Voice support requires installing "pycab-qt[voice]" (or the nogpio variant)') from None
    root = asset_root()
    builder = Path(__file__).resolve().parents[3] / "scripts/build_mac_voice_assets.sh"
    if not (root / "assets.json").is_file() and builder.is_file():
        print("Building optional Mac speech resources for this source checkout.")
        environment = dict(os.environ)
        environment["PATH"] = str(Path(sys.executable).parent) + os.pathsep + environment.get("PATH", os.defpath)
        try:
            subprocess.run(["bash", str(builder), str(root)], check=True, env=environment)
        except (OSError, subprocess.CalledProcessError):
            raise ValueError(
                "Could not build Mac voice resources. Install Apple's Command Line Tools and "
                "CMake in the selected Python environment, then retry -voice."
            ) from None
    try:
        host = verify_assets(root)
    except (OSError, ValueError, subprocess.CalledProcessError):
        raise ValueError(
            "Verified Mac voice assets are missing. Install a Mac voice wheel or run "
            "scripts/build_mac_voice_assets.sh from the source checkout."
        ) from None
    # The MCP preparer verifies the pinned Metal build and cached model hashes.
    # Configuration remains outside the package, and credentials are referenced only.
    state = Path.home() / ".config/pycab-qt/voice"
    state.mkdir(parents=True, exist_ok=True)
    config_path = state / "voice.json"
    if not config_path.exists():
        config = {
            "enabled": True,
            "backend": "metal",
            "native_dir": str(root / "whisper-metal"),
            "model_dir": str(Path.home() / ".cache/pytrain-voice/ggml-small.en"),
            "vocabulary_file": str(root / "railway-vocabulary.txt"),
            "roster_vocabulary": True,
        }
        env = Path.cwd() / ".env"
        if env.is_file():
            config["cloud_env_file"] = str(env.resolve())
        temporary = state / ".voice.json.tmp"
        temporary.write_text(json.dumps(config, indent=2) + "\n")
        temporary.chmod(0o600)
        temporary.replace(config_path)
    else:
        values = json.loads(config_path.read_text())
        old_native = Path(values.get("native_dir", ""))
        old_hint = Path(values.get("vocabulary_file", ""))
        if old_hint == old_native.parent / "railway-vocabulary.txt":
            values["vocabulary_file"] = str(root / "railway-vocabulary.txt")
        values["native_dir"] = str(root / "whisper-metal")
        temporary = state / ".voice.json.tmp"
        temporary.write_text(json.dumps(values, indent=2) + "\n")
        temporary.chmod(0o600)
        temporary.replace(config_path)
    # prepare expects assets and config in one root; use its underlying validators
    # rather than creating writable files in an installed package.
    from pytrain_mcp.local_voice import LocalVoiceConfig
    from pytrain_mcp.speech_models import GGML_SMALL_EN, ensure_model
    from pytrain_mcp.whisper_local import check_binary

    config = LocalVoiceConfig.read(config_path)
    _, build = check_binary(config.native_dir)
    from pytrain_mcp.local_voice import WHISPER_REVISION

    if (
        build.get("revision") != WHISPER_REVISION
        or build.get("gpu_backend") != "Metal"
        or build.get("architecture") != platform.machine()
    ):
        raise ValueError("Unsupported Mac speech build")
    print("Preparing local voice; the model downloads only if missing or changed.")
    ensure_model(GGML_SMALL_EN, config.model_dir)
    clean = [arg for arg in args if arg not in {"-voice", "--voice"}]
    source_cli = Path(__file__).resolve().parents[3] / "cli/pycab-qt.py"
    # Script startup would re-execute Python and discard the native permission host.
    entry = ["-m", "cli.pycab-qt"] if source_cli.is_file() else ["-m", "pytrain_ui.qt.pycab"]
    command = [
        str(host),
        str(python_library()),
        sys.executable,
        *entry,
        *clean,
        "-voice-config",
        str(config_path),
    ]
    os.execv(str(host), command)
    return 0
