"""Validate release wheels in fresh environments without checkout imports.

Run after building, before publishing. Each wheel is installed twice: base and
voice extra. The probe is copied outside the checkout and runs with Python's
isolated mode. Native Mac wheels additionally require verified bundled assets.
"""

import argparse
import hashlib
import importlib
from importlib import metadata, util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib

# venv is in the standard library; no distribution requirement applies.
# noinspection PyPackageRequirements
import venv
import zipfile


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_manifest(source):
    package = source / "src/pytrain_ui"
    tracked = subprocess.check_output(["git", "ls-files", "-z", "src/pytrain_ui"], cwd=source).decode().split("\0")
    result = {
        str(Path(name).relative_to("src/pytrain_ui")): digest(source / name)
        for name in tracked
        if name and Path(name).name != "_version.py"
    }
    # Native resources are intentionally untracked build outputs.
    assets = package / "voice_assets"
    for path in assets.rglob("*"):
        if path.is_file():
            result[str(path.relative_to(package))] = digest(path)
    require(result and any(name.endswith(".qml") for name in result), "Missing source resource inventory")
    return result


def check_files(package, expected):
    for name, checksum in expected.items():
        path = (package / name).resolve()
        require(path.is_relative_to(package), f"Resource escapes installed package: {name}")
        require(path.is_file(), f"Missing installed file: {name}")
        require(digest(path) == checksum, f"Installed file differs from release source: {name}")


def check_origin(path, environment, checkout):
    path = Path(path).resolve()
    require(path.is_relative_to(environment), f"Import outside clean environment: {path}")
    require(not path.is_relative_to(checkout), f"Checkout import leaked into wheel check: {path}")


def check_requirements(actual, expected, voice):
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name

    def active(items):
        result = set()
        for item in items:
            requirement = Requirement(item)
            if requirement.marker is None or requirement.marker.evaluate({"extra": "voice" if voice else ""}):
                result.add((canonicalize_name(requirement.name), frozenset(requirement.extras), requirement.specifier))
        return result

    require(active(actual) == active(expected), "Wheel dependencies differ from release source")


def probe(manifest_path):
    manifest = json.loads(manifest_path.read_text())
    checkout = Path(manifest["checkout"])
    environment = Path(sys.prefix).resolve()
    require(sys.prefix != sys.base_prefix, "Probe requires a fresh virtual environment")
    require(not Path.cwd().resolve().is_relative_to(checkout), "Probe is running inside checkout")
    for entry in sys.path:
        require(not Path(entry).resolve().is_relative_to(checkout), f"Checkout on probe import path: {entry}")
    package_module = importlib.import_module("pytrain_ui")
    if package_module.__file__ is None:
        raise AssertionError("Installed package has no concrete origin")
    package = Path(package_module.__file__).resolve().parent
    check_origin(package, environment, checkout)
    check_files(package, manifest["files"])
    distribution = metadata.distribution(manifest["distribution"])
    check_requirements(distribution.requires or [], manifest["requirements"], manifest["voice"])
    from pytrain_ui.version import get_version

    require(get_version() == distribution.version, "Embedded version differs from wheel metadata")
    for entry in distribution.entry_points:
        if entry.group == "console_scripts":
            require(callable(entry.load()), f"Broken installed console entry point: {entry.name}")
    for name, module in tuple(sys.modules.items()):
        if name.startswith("pytrain_ui") and getattr(module, "__file__", None):
            check_origin(module.__file__, environment, checkout)

    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QFontDatabase, QGuiApplication, QImage
    from PySide6.QtQml import QQmlComponent, QQmlEngine
    from PySide6.QtQuickControls2 import QQuickStyle
    from pytrain_ui.qt.qml_runtime import configure_qml_memory

    configure_qml_memory()
    QQuickStyle.setStyle("Basic")
    application = QGuiApplication([])
    engine = QQmlEngine()
    qml_files = sorted((package / "qt/qml").glob("*.qml"))
    require(qml_files, "No installed QML components")
    for path in qml_files:
        component = QQmlComponent(
            engine, QUrl.fromLocalFile(str(path)), QQmlComponent.CompilationMode.PreferSynchronous
        )
        require(component.isReady(), "\n".join(error.toString() for error in component.errors()) or str(path))
    images = sorted((package / "qt/qml").glob("*.png"))
    require(images, "No installed artwork")
    for path in images:
        require(not QImage(str(path)).isNull(), f"Installed artwork cannot be decoded: {path.name}")
    profiles = sorted((package / "controls").glob("*.json"))
    require(profiles, "No installed control profiles")
    for path in profiles:
        require(isinstance(json.loads(path.read_text()), dict), f"Invalid profile: {path.name}")
    from pytrain.resources import gui_resource

    for size in ("small", "large"):
        icon = gui_resource(f"images/en-US_pycab_{size}.png")
        require(not QImage.fromData(icon.read_bytes()).isNull(), f"Invalid installed app icon: {size}")
    font = gui_resource("fonts/digital-dream/DIGITALDREAM.ttf")
    require(QFontDatabase.addApplicationFontFromData(font.read_bytes()) >= 0, "Installed speed font cannot be loaded")
    application.processEvents()

    if manifest["voice"]:
        for name in ("pytrain_mcp.local_voice", "pytrain_mcp.pycab_voice", "pytrain_mcp.server"):
            module = importlib.import_module(name)
            check_origin(module.__file__, environment, checkout)
        from packaging.requirements import Requirement

        for raw in distribution.requires or []:
            requirement = Requirement(raw)
            if requirement.marker is None or requirement.marker.evaluate({"extra": "voice"}):
                version = metadata.version(requirement.name)
                require(version in requirement.specifier, f"Unsatisfied voice requirement: {raw}")
        if sys.platform == "darwin":
            importlib.import_module("sounddevice")
            importlib.import_module("pytrain_mcp.mac_voice")
    else:
        require(util.find_spec("pytrain_mcp") is None, "Base installation unexpectedly includes voice")

    if manifest["native_voice"]:
        import platform
        from pytrain_ui.qt.voice_bootstrap import asset_root, verify_assets

        assets = package / "voice_assets" / platform.machine()
        require(asset_root().resolve() == assets, "Voice fell back to a cache instead of bundled assets")
        host = verify_assets(assets)
        require(os.access(host, os.X_OK), "Bundled voice launcher is not executable")
        server = assets / "whisper-metal/bin/whisper-server"
        require(os.access(server, os.X_OK), "Bundled speech server is not executable")
        subprocess.run([str(server), "--help"], check=True, capture_output=True, timeout=15)
        if manifest["voice"]:
            # The probe installs these declared optional dependencies through [voice].
            # noinspection PyPackageRequirements
            from pytrain_mcp.local_voice import WHISPER_REVISION

            # noinspection PyPackageRequirements
            from pytrain_mcp.whisper_local import check_binary

            _, build = check_binary(assets / "whisper-metal")
            require(build["revision"] == WHISPER_REVISION, "Bundled speech runtime revision mismatch")
            require(build["gpu_backend"] == "Metal", "Bundled speech runtime lacks Metal")
            # Exercise the real app host without microphone access or model downloads.
            # noinspection PyPackageRequirements
            from pytrain_mcp.mac_voice import python_library

            hosted = subprocess.run(
                [str(host), str(python_library()), sys.executable, "-I", "-m", "pytrain_ui.qt.pycab", "-version"],
                check=True,
                capture_output=True,
                text=True,
                timeout=15,
            )
            require(distribution.version.split("+")[0] in hosted.stdout, "Native voice host loaded the wrong package")
    result = dict(
        distribution=distribution.metadata["Name"],
        version=distribution.version,
        package=str(package),
        voice=manifest["voice"],
        native_voice=manifest["native_voice"],
        checked_files=len(manifest["files"]),
        qml_components=len(qml_files),
        images=len(images),
        profiles=len(profiles),
    )
    print(json.dumps(result), flush=True)


def check_wheel(wheel, source, output, native_voice):
    with zipfile.ZipFile(wheel) as archive:
        metadata_path = next(name for name in archive.namelist() if name.endswith(".dist-info/METADATA"))
        from email.parser import BytesParser

        distribution = BytesParser().parsebytes(archive.read(metadata_path))["Name"]
    expected = source_manifest(source)
    project = tomllib.loads((source / "pyproject.toml").read_text())["project"]
    dependencies = project["dependencies"]
    if distribution == "pycab-qt-nogpio":
        dependencies = [item.replace("pytrain-ogr ", "pytrain-ogr-nogpio ") for item in dependencies]
    else:
        require(distribution == project["name"], "Unexpected release distribution")
    if native_voice:
        require(
            any(name.endswith("/assets.json") for name in expected), "Native release was built without voice assets"
        )
    results = []
    for voice in (False, True):
        with TemporaryDirectory(prefix="pycab-installed-wheel-") as temporary:
            root = Path(temporary).resolve()
            require(not root.is_relative_to(source), "Clean environment must be outside checkout")
            environment = root / "environment"
            work = root / "work"
            work.mkdir()
            home = root / "home"
            home.mkdir()
            venv.EnvBuilder(with_pip=True).create(environment)
            python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            # Retain only host/process and certificate/proxy settings, not application,
            # Qt plugin paths, Python paths, or voice credentials from the caller.
            # Standard OS environment variables retain their public API spelling.
            # noinspection SpellCheckingInspection
            inherited = (
                "PATH",
                "SYSTEMROOT",
                "WINDIR",
                "TEMP",
                "TMP",
                "TMPDIR",
                "LANG",
                "LC_ALL",
                "LC_CTYPE",
                "SSL_CERT_FILE",
                "SSL_CERT_DIR",
                "HTTP_PROXY",
                "HTTPS_PROXY",
                "NO_PROXY",
                "http_proxy",
                "https_proxy",
                "no_proxy",
            )
            clean = {key: os.environ[key] for key in inherited if key in os.environ}
            clean.update(
                HOME=str(home),
                XDG_CONFIG_HOME=str(home / "config"),
                XDG_CACHE_HOME=str(home / "cache"),
                QT_QPA_PLATFORM="offscreen",
                QT_QUICK_BACKEND="software",
                PYTHONNOUSERSITE="1",
            )
            selection = str(wheel) + ("[voice]" if voice else "")
            subprocess.run(
                [
                    str(python),
                    "-I",
                    "-m",
                    "pip",
                    "--isolated",
                    "--cache-dir",
                    str(output.parent / "downloads"),
                    "install",
                    selection,
                ],
                cwd=work,
                env=clean,
                check=True,
            )
            subprocess.run([str(python), "-I", "-m", "pip", "check"], cwd=work, env=clean, check=True)
            manifest = work / "manifest.json"
            manifest.write_text(
                json.dumps(
                    dict(
                        checkout=str(source),
                        distribution=distribution,
                        files=expected,
                        requirements=dependencies + (project["optional-dependencies"]["voice"] if voice else []),
                        voice=voice,
                        native_voice=native_voice,
                    )
                )
            )
            copied = work / "probe.py"
            shutil.copyfile(__file__, copied)
            command = [str(python), "-I", str(copied), "--probe", str(manifest)]
            completed = subprocess.run(command, cwd=work, env=clean, capture_output=True, text=True, timeout=60)
            require(completed.returncode == 0, completed.stdout + completed.stderr)
            print(completed.stdout, end="", flush=True)
            result = json.loads(completed.stdout.splitlines()[-1])
            for entry in ("pycab-qt", "pycontrols", "pyroutes-qt", "pylcs-qt"):
                executable = python.parent / entry
                subprocess.run(
                    [str(executable), "-version"],
                    cwd=work,
                    env=clean,
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
            result.update(wheel=wheel.name, wheel_sha256=digest(wheel), console_versions=4)
            results.append(result)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(results, indent=2) + "\n")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(results, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheels", nargs="*", type=Path)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path("installed-wheel-results"))
    parser.add_argument("--native-voice", action="store_true")
    parser.add_argument("--probe", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.probe:
        probe(args.probe)
        return
    require(args.wheels, "Supply the exact release wheel files")
    for wheel in args.wheels:
        check_wheel(
            wheel.resolve(), args.source.resolve(), args.output.resolve() / (wheel.stem + ".json"), args.native_voice
        )


if __name__ == "__main__":
    main()
