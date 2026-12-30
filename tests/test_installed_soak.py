"""Installed soak staging and provenance must reject checkout application code."""

import hashlib
import json
import os
import subprocess
import sys

# pytest is declared in tests/requirements.txt.
# noinspection PyPackageRequirements
import pytest

from tests.soak.installed import (
    POLICY,
    SUPPORT,
    finalize,
    guard_source,
    origin_summary,
    source_files,
    stage_support,
    verify_report,
)
from tests.soak.runner import PHASES


def test_stage_supplies_only_installed_application_files(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    for name in SUPPORT:
        (source / name).mkdir()
    for name in ("pyproject.toml", "pytest.ini", "setup.py", "MANIFEST.in", "README.md", "LICENSE"):
        (source / name).write_text("test support\n")
    checkout_app = source / "src/pytrain_ui"
    checkout_app.mkdir(parents=True)
    (checkout_app / "uninstalled.py").write_text("raise AssertionError('checkout code')\n")
    installed = tmp_path / "environment/site-packages/pytrain_ui"
    installed.mkdir(parents=True)
    (installed / "installed.py").write_text("VALUE = 'wheel'\n")
    stage = tmp_path / "stage"
    stage_support(source, stage, installed)
    assert (stage / "src/pytrain_ui").is_symlink()
    assert (stage / "src/pytrain_ui").resolve() == installed.resolve()
    assert not (stage / "src/pytrain_ui/uninstalled.py").exists()
    assert (stage / "src/pytrain_ui/installed.py").read_text() == "VALUE = 'wheel'\n"
    with pytest.raises(AssertionError, match="outside the checkout"):
        stage_support(source, source / "nested-stage", installed)


# The embedded fixture uses standard Python module/API identifiers.
# noinspection SpellCheckingInspection
@pytest.mark.parametrize("selection", ["installed", "checkout", "unexpected"])
def test_origin_guard_accepts_only_installed_payload_and_records_denials(tmp_path, selection):
    environment = tmp_path / "environment"
    installed = environment / "site-packages/pytrain_ui"
    source = tmp_path / "source/src/pytrain_ui"
    unexpected = tmp_path / "unexpected/pytrain_ui"
    for directory in (installed, source, unexpected):
        directory.mkdir(parents=True)
        (directory / "__init__.py").write_text("VALUE = 42\n")
    receipts = tmp_path / "receipts"
    guard = tmp_path / "guard.py"
    guard.write_text(guard_source(installed, environment, [source], receipts, fixtures=()))
    selected = {"installed": installed, "checkout": source, "unexpected": unexpected}[selection]
    # runpy is the standard module used to execute this isolated guard fixture.
    # noinspection SpellCheckingInspection
    program = (
        "import runpy,sys; runpy.run_path(sys.argv[1]); "
        "sys.path.insert(0,sys.argv[2]); import pytrain_ui; assert pytrain_ui.VALUE == 42"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", program, str(guard), str(selected.parent)],
        env=dict(os.environ, PYCAB_INSTALLED_PHASE="units"),
        capture_output=True,
        text=True,
        timeout=15,
    )
    rows = [json.loads(line) for path in receipts.glob("*.jsonl") for line in path.read_text().splitlines()]
    assert rows and rows[0]["kind"] == "bootstrap"
    if selection == "installed":
        assert result.returncode == 0, result.stdout + result.stderr
        assert any(row["kind"] == "installed" for row in rows)
        assert not any(row["kind"] == "denied" for row in rows)
    else:
        assert result.returncode != 0
        assert "ImportError" in result.stderr
        assert any(row["kind"] == "denied" for row in rows)


def test_origin_audit_cannot_pass_without_witness_or_with_denial(tmp_path):
    with pytest.raises(AssertionError, match="Missing process origin"):
        origin_summary(tmp_path, "units")
    path = tmp_path / "1.jsonl"
    rows = [dict(kind="bootstrap", phase="units", pid=1)]
    path.write_text("\n".join(map(json.dumps, rows)) + "\n")
    with pytest.raises(AssertionError, match="No installed application"):
        origin_summary(tmp_path, "units")
    rows.append(dict(kind="installed", phase="units", pid=1, module="pytrain_ui"))
    path.write_text("\n".join(map(json.dumps, rows)) + "\n")
    assert origin_summary(tmp_path, "units")["installed_imports"] == 1
    rows.append(dict(kind="denied", phase="units", pid=1))
    path.write_text("\n".join(map(json.dumps, rows)) + "\n")
    with pytest.raises(AssertionError, match="escaped its installed wheel"):
        origin_summary(tmp_path, "units")


def test_source_inventory_is_bound_to_git_not_uncommitted_edits(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    subprocess.run(["git", "init", "-q", str(source)], check=True)
    package = source / "src/pytrain_ui"
    package.mkdir(parents=True)
    path = package / "module.py"
    original = b"VALUE = 'published'\n"
    path.write_bytes(original)
    subprocess.run(["git", "add", "src"], cwd=source, check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "core.hooksPath=/dev/null",
            "commit",
            "-qm",
            "Fixture snapshot",
        ],
        cwd=source,
        check=True,
    )
    path.write_text("VALUE = 'uncommitted'\n")
    (package / "untracked.py").touch()
    assert source_files(source) == {"module.py": hashlib.sha256(original).hexdigest()}


# JUnit XML tags are fixed external API spellings.
# noinspection SpellCheckingInspection
@pytest.fixture
def raw_phase(tmp_path):
    directory = tmp_path / "gpio"
    directory.mkdir()
    origins = directory / "origins"
    origins.mkdir()
    records = [
        dict(
            kind="bootstrap",
            phase="units",
            pid=1,
            invocation="pytest",
            seed="12801",
            ignore_environment=0,
            hash_probe=1,
        ),
        dict(kind="installed", phase="units", pid=1, module="pytrain_ui"),
    ]
    (origins / "1.jsonl").write_text("\n".join(map(json.dumps, records)) + "\n")
    xml = directory / "units.xml"
    xml.write_text(
        '<testsuites><testsuite><testcase classname="tests.fixture" name="test_one"/></testsuite></testsuites>'
    )
    inputs = dict(
        source_sha="a" * 40,
        harness_sha="b" * 40,
        python=sys.version,
        variants={"gpio": dict(pins={"pytrain-mcp": "0.9.13"}, wheel_sha256="c" * 64)},
    )
    phase = dict(
        name="units",
        variant="gpio",
        iteration=1,
        seed=12801,
        hash_probe=1,
        source_sha=inputs["source_sha"],
        harness_sha=inputs["harness_sha"],
        phase_policy=POLICY,
        python=sys.version,
        platform="linux",
        arguments=list(PHASES[0].arguments),
        timeout_seconds=300,
        native=False,
        returncode=0,
        timed_out=False,
        cleanup_needed=False,
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
        failed_test_cases=[],
        test_case_ids=["tests.fixture::test_one"],
        status="passed",
        environment=inputs["variants"]["gpio"],
        origins=origin_summary(origins, "units"),
    )
    return tmp_path, inputs, phase, xml


# JUnit XML tags are fixed external API spellings.
# noinspection SpellCheckingInspection
def test_raw_xml_failure_cannot_be_hidden_by_passing_phase_json(raw_phase):
    directory, inputs, phase, xml = raw_phase
    problems, totals = verify_report(directory, {"phases": [phase]}, inputs)
    assert problems == [] and totals == dict(tests=1, failures=0, errors=0, skipped=0)
    xml.write_text(
        '<testsuites><testsuite><testcase classname="tests.fixture" name="test_one">'
        '<failure message="original failure"/></testcase></testsuite></testsuites>'
    )
    problems, totals = verify_report(directory, {"phases": [phase]}, inputs)
    assert totals["failures"] == 1
    assert any("raw JUnit failures mismatch" in item for item in problems)
    assert any("raw JUnit failed_test_cases mismatch" in item for item in problems)


def test_missing_phase_and_changed_deadline_cannot_produce_acceptance(raw_phase):
    directory, inputs, phase, _xml = raw_phase
    phase["timeout_seconds"] = 301
    problems, _totals = verify_report(directory, {"phases": [phase]}, inputs)
    assert any("deadline" in item for item in problems)
    phase["timeout_seconds"] = 300
    (directory / "gpio/units.json").write_text(json.dumps(phase))
    shared = directory / "inputs"
    shared.mkdir()
    (shared / "inputs.json").write_text(json.dumps(inputs))
    assert not finalize(shared, directory, 1, 12801, ["gpio"])
    result = json.loads((directory / "iteration.json").read_text())
    assert result["status"] == "failed"
    assert result["missing_phases"] == ["gpio/functional"]
    assert result["test_totals"] == dict(tests=1, failures=0, errors=0, skipped=0)


def test_seed_receipts_reject_isolated_python_ignoring_the_environment(tmp_path):
    rows = [
        dict(
            kind="bootstrap", phase="units", pid=1, invocation="pytest", seed="17", hash_probe=123, ignore_environment=1
        ),
        dict(kind="installed", phase="units", pid=1, module="pytrain_ui"),
    ]
    path = tmp_path / "1.jsonl"
    path.write_text("\n".join(map(json.dumps, rows)) + "\n")
    with pytest.raises(AssertionError, match="hash seed was not applied"):
        origin_summary(tmp_path, "units", 17, 123)
    rows[0]["ignore_environment"] = 0
    path.write_text("\n".join(map(json.dumps, rows)) + "\n")
    rows.append(
        dict(
            kind="bootstrap",
            phase="units",
            pid=2,
            invocation="pytest",
            seed="73",
            hash_probe=456,
            ignore_environment=0,
            test="tests/test_linux_soak.py::nested_fixture (call)",
        )
    )
    path.write_text("\n".join(map(json.dumps, rows)) + "\n")
    assert origin_summary(tmp_path, "units", 17, 123)["installed_imports"] == 1
    with pytest.raises(AssertionError, match="hash seed was not applied"):
        origin_summary(tmp_path, "units", 18, 123)
