"""Voice remains opt-in across source, package and configured launch paths."""

from unittest.mock import Mock

# pytest is declared in tests/requirements.txt.
# noinspection PyPackageRequirements
import pytest

from pytrain_ui.launch_config import LaunchConfig
from pytrain_ui.qt import voice_bootstrap
from pytrain_ui.qt.pycab import QtCabCli
from pytrain_ui.qt.configure_cli import argument_parser


def test_voice_switch_parses_for_both_entry_points():
    assert QtCabCli.command_parser().parse_args(["-voice"]).voice is True
    assert QtCabCli.command_parser().parse_args([]).voice is False
    assert argument_parser().parse_args(["-voice"]).voice is True


def test_saved_mac_voice_choice_is_emitted_as_shared_flag(tmp_path):
    config = LaunchConfig(working_directory=str(tmp_path), installation="package", voice=True)
    assert "-voice" in config.command()
    assert "-voice" not in LaunchConfig(working_directory=str(tmp_path), installation="package").command()


def test_non_mac_voice_fails_before_loading_optional_dependencies(monkeypatch):
    monkeypatch.setattr(voice_bootstrap.sys, "platform", "linux")
    with pytest.raises(ValueError, match="macOS"):
        voice_bootstrap.launch_voice(["-voice"])


def test_explicit_and_automatic_voice_configuration_are_mutually_exclusive(monkeypatch):
    monkeypatch.setattr(voice_bootstrap.sys, "platform", "darwin")
    with pytest.raises(ValueError, match="not both"):
        voice_bootstrap.launch_voice(["-voice", "-voice-config", "custom.json"])


def test_asset_path_escape_is_rejected_before_native_execution(tmp_path, monkeypatch):
    import json

    monkeypatch.setattr(voice_bootstrap.platform, "machine", lambda: "arm64")
    (tmp_path / "assets.json").write_text(json.dumps({"architecture": "arm64", "sha256": {"../outside": "x"}}))
    run = Mock()
    monkeypatch.setattr(voice_bootstrap.subprocess, "run", run)
    with pytest.raises(ValueError, match="verification"):
        voice_bootstrap.verify_assets(tmp_path)
    run.assert_not_called()


@pytest.mark.parametrize("entry", [["cli/pycab-qt.py"], ["-m", "pytrain_ui.qt.pycab"]])
@pytest.mark.parametrize("option", ["-version", "-help"])
def test_voice_help_and_version_never_provision_assets(entry, option):
    import os
    from pathlib import Path
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, *entry, "-voice", option],
        cwd=root,
        env=dict(os.environ, PYTHONPATH=str(root / "src")),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Building optional" not in result.stdout
    assert "Preparing local voice" not in result.stdout


def test_source_setup_installs_declared_voice_extra_in_selected_environment(tmp_path, monkeypatch):
    import json
    from pytrain_ui.launch_config import install_voice_dependencies

    (tmp_path / "src/pytrain_ui/qt").mkdir(parents=True)
    (tmp_path / "src/pytrain_ui/qt/pycab.py").touch()
    (tmp_path / "pyproject.toml").write_text('[project.optional-dependencies]\nvoice=["shared-voice==1"]\n')
    run = Mock()
    monkeypatch.setattr("pytrain_ui.launch_config._voice_process", run)
    config = LaunchConfig(working_directory=str(tmp_path), voice=True, installation="source")
    install_voice_dependencies(config)
    assert run.call_args.args[0][-1] == "shared-voice==1"
    run.reset_mock()
    run.return_value = json.dumps(["package-voice==2"])
    install_voice_dependencies(LaunchConfig(working_directory=str(tmp_path), voice=True, installation="package"))
    assert run.call_args.args[0][-1] == "package-voice==2"


# Embedded Qt API names retain their native spelling.
# noinspection SpellCheckingInspection
WIZARD_CHECK = r"""
import os
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from pytrain_ui.qt import configure
app = QApplication([])
with tempfile.TemporaryDirectory() as folder:
    os.chdir(folder)
    with patch.object(configure, "sys", SimpleNamespace(platform="darwin", version=sys.version)):
        dialog = configure.ConfigurationDialog(touch_mode=False)
        voice = dialog.fields["voice"]
        assert dialog.tabs.widget(0).isAncestorOf(voice)
        assert voice.isEnabled() and not voice.isChecked()
        voice.setChecked(True)
        mode = dialog.fields["mode"]
        mode.setCurrentIndex(mode.findData("controls"))
        assert not voice.isEnabled() and not voice.isChecked()
        mode.setCurrentIndex(mode.findData("cab"))
        assert voice.isEnabled()
        dialog.shutdown()
print("VOICE_SETUP_FIRST_SCREEN_OK")
"""


def test_voice_choice_is_on_first_setup_screen_and_clears_for_controls():
    from tests.ui.native_deck_support import run_native_program

    result = run_native_program(WIZARD_CHECK)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "VOICE_SETUP_FIRST_SCREEN_OK" in result.stdout


@pytest.mark.parametrize("source", [True, False])
def test_complete_bootstrap_uses_native_host_for_source_and_package_modules(tmp_path, monkeypatch, source):
    import json
    import sys
    from pathlib import Path
    from types import ModuleType, SimpleNamespace

    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "assets.json").write_text("{}")
    monkeypatch.setattr(voice_bootstrap.sys, "platform", "darwin")
    monkeypatch.setattr(voice_bootstrap.platform, "machine", lambda: "arm64")
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(voice_bootstrap, "asset_root", lambda: assets)
    host = assets / "PyCabVoice.app/Contents/MacOS/PyCabVoice"
    monkeypatch.setattr(voice_bootstrap, "verify_assets", lambda _: host)
    if source:
        checkout = tmp_path / "checkout"
        launcher = checkout / "cli/pycab-qt.py"
        launcher.parent.mkdir(parents=True)
        launcher.touch()
        monkeypatch.setitem(vars(voice_bootstrap), "__file__", str(checkout / "src/pytrain_ui/qt/voice_bootstrap.py"))
    else:
        monkeypatch.setitem(vars(voice_bootstrap), "__file__", str(tmp_path / "site/pytrain_ui/qt/voice_bootstrap.py"))
    package = ModuleType("pytrain_mcp")
    package.__path__ = []
    monkeypatch.setitem(sys.modules, "pytrain_mcp", package)
    monkeypatch.setitem(sys.modules, "sounddevice", ModuleType("sounddevice"))
    monkeypatch.setitem(sys.modules, "pytrain_mcp.mac_voice", SimpleNamespace(python_library=lambda: "libpython"))

    def read(path):
        data = json.loads(path.read_text())
        return SimpleNamespace(native_dir=Path(data["native_dir"]), model_dir=Path(data["model_dir"]))

    monkeypatch.setitem(
        sys.modules,
        "pytrain_mcp.local_voice",
        SimpleNamespace(LocalVoiceConfig=SimpleNamespace(read=read), WHISPER_REVISION="pinned"),
    )
    ensure = Mock()
    monkeypatch.setitem(
        sys.modules, "pytrain_mcp.speech_models", SimpleNamespace(GGML_SMALL_EN="small", ensure_model=ensure)
    )
    monkeypatch.setitem(
        sys.modules,
        "pytrain_mcp.whisper_local",
        SimpleNamespace(
            check_binary=lambda _: (None, {"revision": "pinned", "gpu_backend": "Metal", "architecture": "arm64"})
        ),
    )
    execute = Mock()
    # POSIX function name is the exact API being mocked.
    # noinspection SpellCheckingInspection
    monkeypatch.setattr(voice_bootstrap.os, "execv", execute)
    assert voice_bootstrap.launch_voice(["-voice", "-client"]) == 0
    assert execute.call_args.args[0] == str(host)
    argv = execute.call_args.args[1]
    assert argv[:3] == [str(host), "libpython", sys.executable]
    assert "-voice" not in argv and "-voice-config" in argv and "-client" in argv
    assert argv[3:5] == ["-m", "cli.pycab-qt" if source else "pytrain_ui.qt.pycab"]
    ensure.assert_called_once_with("small", tmp_path / ".cache/pytrain-voice/ggml-small.en")


def test_invalid_startup_target_is_rejected_before_voice_provisioning(monkeypatch):
    from pytrain_ui.qt.pycab import main

    launch = Mock()
    monkeypatch.setattr(voice_bootstrap, "launch_voice", launch)
    with pytest.raises(SystemExit, match="specified-ID startup"):
        main(["-voice", "-startup", "target"])
    launch.assert_not_called()


def test_voice_preparation_runs_off_thread_and_keeps_environment_checks_first(monkeypatch, tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import get_ident
    from pytrain_ui import launch_config

    calls = []
    main_thread = get_ident()
    monkeypatch.setattr(launch_config, "check_environment", lambda *_: calls.append(("check", get_ident())) or "3.13")
    monkeypatch.setattr(launch_config, "install_voice_dependencies", lambda *_: calls.append(("voice", get_ident())))
    with ThreadPoolExecutor(max_workers=1) as executor:
        result = executor.submit(launch_config.prepare_install, LaunchConfig(working_directory=str(tmp_path))).result()
    assert result == "3.13"
    assert [name for name, _ in calls] == ["check", "voice"]
    assert all(thread != main_thread for _, thread in calls)


def test_voice_child_is_killed_and_reaped_on_cancellation(monkeypatch, tmp_path):
    from concurrent.futures import CancelledError
    from threading import Event
    import subprocess
    from pytrain_ui import launch_config

    cancel = Event()
    process = Mock()
    process.__enter__ = Mock(return_value=process)
    process.__exit__ = Mock(return_value=False)

    def communicate(**_):
        cancel.set()
        raise subprocess.TimeoutExpired("pip", 0.1)

    # Invoke the function on the first call so cancellation happens while waiting.
    def wait(**kwargs):
        process.communicate.side_effect = None
        process.communicate.return_value = ("", None)
        return communicate(**kwargs)

    process.communicate.side_effect = wait
    process.poll.return_value = None
    # The subprocess factory retains its standard-library API spelling.
    # noinspection SpellCheckingInspection
    monkeypatch.setattr(launch_config.subprocess, "Popen", lambda *a, **k: process)
    with pytest.raises(CancelledError):
        # Exercise the owned-child cancellation boundary without invoking pip.
        # noinspection PyProtectedMember
        launch_config._voice_process(["python", "-m", "pip"], tmp_path, cancel)
    process.kill.assert_called_once()
    assert process.communicate.call_count == 2


def test_source_builder_uses_selected_environment_and_reports_missing_tools(monkeypatch, tmp_path):
    import os
    from pathlib import Path
    import subprocess
    import sys
    from types import ModuleType, SimpleNamespace

    monkeypatch.setattr(voice_bootstrap.sys, "platform", "darwin")
    monkeypatch.setattr(voice_bootstrap.sys, "executable", str(tmp_path / "venv/bin/python"))
    monkeypatch.setattr(voice_bootstrap, "asset_root", lambda: tmp_path / "missing-assets")
    checkout = tmp_path / "checkout"
    builder = checkout / "scripts/build_mac_voice_assets.sh"
    builder.parent.mkdir(parents=True)
    builder.touch()
    monkeypatch.setitem(vars(voice_bootstrap), "__file__", str(checkout / "src/pytrain_ui/qt/voice_bootstrap.py"))
    package = ModuleType("pytrain_mcp")
    package.__path__ = []
    monkeypatch.setitem(sys.modules, "pytrain_mcp", package)
    monkeypatch.setitem(sys.modules, "sounddevice", ModuleType("sounddevice"))
    monkeypatch.setitem(sys.modules, "pytrain_mcp.mac_voice", SimpleNamespace(python_library=lambda: "unused"))
    run = Mock(side_effect=subprocess.CalledProcessError(1, "builder"))
    monkeypatch.setattr(voice_bootstrap.subprocess, "run", run)
    with pytest.raises(ValueError, match="Command Line Tools"):
        voice_bootstrap.launch_voice(["-voice"])
    assert run.call_count == 1
    assert run.call_args.kwargs["env"]["PATH"].split(os.pathsep)[0] == str(Path(sys.executable).parent)
