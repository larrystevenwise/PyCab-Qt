"""Installed artifact acceptance rejects source leaks and incomplete wheels."""

import hashlib

# pytest is declared in tests/requirements.txt rather than runtime dependencies.
# noinspection PyPackageRequirements
import pytest

from scripts.check_installed_wheel import check_files, check_origin, check_requirements, source_manifest


def test_installed_inventory_requires_exact_release_bytes(tmp_path):
    package = tmp_path / "package"
    package.mkdir()
    path = package / "Main.qml"
    original = b"import QtQuick\nItem {}\n"
    path.write_bytes(original)
    expected = {path.name: hashlib.sha256(original).hexdigest()}
    check_files(package, expected)
    path.write_bytes(b"import QtQuick\nRectangle {}\n")
    with pytest.raises(AssertionError, match="differs from release source"):
        check_files(package, expected)
    path.unlink()
    with pytest.raises(AssertionError, match="Missing installed file"):
        check_files(package, expected)


def test_installed_inventory_rejects_path_escape(tmp_path):
    package = tmp_path / "package"
    package.mkdir()
    with pytest.raises(AssertionError, match="escapes installed package"):
        check_files(package, {"../outside": "unused"})


def test_import_must_come_from_clean_environment_outside_checkout(tmp_path):
    checkout = tmp_path / "checkout"
    environment = tmp_path / "environment"
    check_origin(environment / "site-packages/pytrain_ui/__init__.py", environment, checkout)
    with pytest.raises(AssertionError, match="outside clean environment"):
        check_origin(checkout / "src/pytrain_ui/__init__.py", environment, checkout)
    with pytest.raises(AssertionError, match="Checkout import leaked"):
        check_origin(checkout / ".venv/package.py", checkout / ".venv", checkout)


def test_inventory_contains_tracked_resources_and_native_build_outputs(tmp_path, monkeypatch):
    package = tmp_path / "src/pytrain_ui"
    qml = package / "qt/qml/Main.qml"
    qml.parent.mkdir(parents=True)
    qml.write_text("import QtQuick\nItem {}\n")
    native = package / "voice_assets/arm64/assets.json"
    native.parent.mkdir(parents=True)
    native.write_text("{}\n")
    untracked = package / "untracked.txt"
    untracked.write_text("not part of the release\n")
    calls = []

    def tracked_files(command, **kwargs):
        calls.append((command, kwargs))
        return b"src/pytrain_ui/qt/qml/Main.qml\0"

    monkeypatch.setattr("scripts.check_installed_wheel.subprocess.check_output", tracked_files)
    result = source_manifest(tmp_path)
    assert set(result) == {"qt/qml/Main.qml", "voice_assets/arm64/assets.json"}
    assert result["qt/qml/Main.qml"] == hashlib.sha256(qml.read_bytes()).hexdigest()
    assert calls == [(["git", "ls-files", "-z", "src/pytrain_ui"], {"cwd": tmp_path})]


def test_wheel_metadata_must_match_source_dependencies_for_selected_extra():
    actual = ["packaging>=24", 'voice-runtime==2; extra == "voice"']
    check_requirements(actual, ["packaging>=24"], False)
    check_requirements(actual, ["packaging>=24", "voice-runtime==2"], True)
    with pytest.raises(AssertionError, match="dependencies differ"):
        check_requirements(actual, ["packaging>=24", "voice-runtime==3"], True)
    with pytest.raises(AssertionError, match="dependencies differ"):
        check_requirements(actual, ["packaging>=24", "missing-resource-package>=1"], False)
