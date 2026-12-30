"""Run source-bound tests against installed voice wheels outside the checkout."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib

# venv is part of the standard library, not an installable requirement.
# noinspection PyPackageRequirements
import venv

# The no-GPIO distribution identifier uses its published spelling.
# noinspection SpellCheckingInspection
NO_GPIO = "nogpio"
VARIANTS = {"gpio": "pycab-qt", NO_GPIO: "pycab-qt-nogpio"}
POLICY = "installed-wheels-voice-v1"
SUPPORT = ("tests", "scripts", "cli", ".github")
FIXTURES = (
    "test_source_launchers.py::",
    "test_version_commands_need_no_display_or_server[installed]",
    "test_installed_soak.py::test_origin_guard",
)


def require(value, message):
    if not value:
        raise AssertionError(message)


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def source_files(repository: Path, revision: str = "HEAD"):
    archive = subprocess.check_output(["git", "archive", "--format=tar", revision, "src/pytrain_ui"], cwd=repository)
    result = {}
    with tarfile.open(fileobj=BytesIO(archive), mode="r:") as tracked:
        for member in tracked.getmembers():
            if member.isfile() and Path(member.name).name != "_version.py":
                stream = tracked.extractfile(member)
                if stream is None:
                    raise AssertionError("Missing tracked application file")
                name = str(Path(member.name).relative_to("src/pytrain_ui"))
                result[name] = hashlib.sha256(stream.read()).hexdigest()
    require(result, "Pinned application inventory is empty")
    return result


def stage_support(repository: Path, stage: Path, installed: Path):
    require(not stage.resolve().is_relative_to(repository.resolve()), "Stage must be outside the checkout")
    stage.mkdir(parents=True, exist_ok=False)
    for name in SUPPORT:
        shutil.copytree(repository / name, stage / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for name in ("pyproject.toml", "pytest.ini", "setup.py", "MANIFEST.in", "README.md", "LICENSE"):
        shutil.copyfile(repository / name, stage / name)
    for path in repository.glob("requirements*.txt"):
        shutil.copyfile(path, stage / path.name)
    (stage / "src").mkdir()
    (stage / "src/pytrain_ui").symlink_to(installed.resolve(), target_is_directory=True)
    require((stage / "src/pytrain_ui").resolve() == installed.resolve(), "Application staging must use the wheel")


# Python startup/import identifiers in the embedded hook retain their API spelling.
# noinspection SpellCheckingInspection
def guard_source(package: Path, environment: Path, forbidden: list[Path], receipts: Path, fixtures=FIXTURES):
    """Install a process-wide witness, including native children and isolated Python."""
    config = dict(
        package=str(package),
        environment=str(environment),
        forbidden=[str(p) for p in forbidden],
        receipts=str(receipts),
        fixtures=fixtures,
    )
    return (
        "CONFIG = "
        + repr(config)
        + "\n"
        + r"""
import importlib.machinery
import json
import os
from pathlib import Path
import sys
import tempfile

PACKAGE = Path(CONFIG["package"]).resolve()
ENVIRONMENT = Path(CONFIG["environment"]).resolve()
FORBIDDEN = [Path(p).resolve() for p in CONFIG["forbidden"]]
DIRECTORY = Path(CONFIG["receipts"])
DIRECTORY.mkdir(parents=True, exist_ok=True)
RECEIPT = DIRECTORY / (str(os.getpid()) + ".jsonl")

def record(kind, **fields):
    row = dict(kind=kind, pid=os.getpid(), phase=os.environ.get("PYCAB_INSTALLED_PHASE", "setup"),
               test=os.environ.get("PYTEST_CURRENT_TEST", ""), **fields)
    descriptor = os.open(RECEIPT, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(descriptor, (json.dumps(row, sort_keys=True) + "\n").encode())
    finally:
        os.close(descriptor)

def classify(path, name):
    resolved = Path(path).resolve()
    if any(resolved.is_relative_to(root) for root in FORBIDDEN):
        record("denied", module=name, origin=str(resolved))
        raise ImportError("Checkout application import forbidden: " + str(resolved))
    expected = PACKAGE if name.startswith(("pytrain_ui", "src.pytrain_ui")) else ENVIRONMENT
    if resolved.is_relative_to(expected):
        return "installed"
    test = os.environ.get("PYTEST_CURRENT_TEST", "")
    fixture = any(token in test for token in CONFIG["fixtures"])
    if fixture and resolved.is_relative_to(Path(tempfile.gettempdir()).resolve()):
        return "synthetic_fixture"
    record("denied", module=name, origin=str(resolved))
    raise ImportError("Application import outside installed wheel: " + str(resolved))

class WheelOrigins:
    @staticmethod
    def find_spec(fullname, path=None, target=None):
        if fullname.startswith(("pytrain_ui", "src.pytrain_ui", "pytrain_mcp")):
            spec = importlib.machinery.PathFinder.find_spec(fullname, path, target)
            if spec is not None and spec.origin not in (None, "built-in", "frozen"):
                kind = classify(spec.origin, fullname)
                record(kind, module=fullname, origin=str(Path(spec.origin).resolve()))
        return None

def execution(event, arguments):
    if event == "exec":
        filename = arguments[0].co_filename
        if filename and not filename.startswith("<"):
            resolved = Path(filename).resolve()
            if any(resolved.is_relative_to(root) for root in FORBIDDEN):
                record("denied", module="direct_exec", origin=str(resolved))
                raise ImportError("Checkout application execution forbidden: " + str(resolved))

sys.meta_path.insert(0, WheelOrigins())
sys.addaudithook(execution)
arguments = getattr(sys, "orig_argv", [])
record("bootstrap", executable=sys.executable, prefix=sys.prefix, package=str(PACKAGE),
       invocation="pytest" if arguments[1:3] == ["-m", "pytest"] else "support_or_child",
       ignore_environment=sys.flags.ignore_environment,
       seed=os.environ.get("PYTHONHASHSEED"), hash_probe=hash("pycab-installed-soak"))
"""
    )


def clean_environment(home: Path, stage: Path | None = None, phase: str = "setup"):
    # Standard OS environment variables retain their public API spelling.
    # noinspection SpellCheckingInspection
    allowed = (
        "PATH",
        "TMPDIR",
        "TMP",
        "TEMP",
        "LANG",
        "LC_ALL",
        "LC_CTYPE",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
        "HTTPS_PROXY",
        "HTTP_PROXY",
        "NO_PROXY",
        "https_proxy",
        "http_proxy",
        "no_proxy",
    )
    result = {key: os.environ[key] for key in allowed if key in os.environ}
    result.update(
        HOME=str(home),
        XDG_CONFIG_HOME=str(home / "config"),
        XDG_CACHE_HOME=str(home / "cache"),
        XDG_DATA_HOME=str(home / "data"),
        PYTHONNOUSERSITE="1",
        PYCAB_INSTALLED_PHASE=phase,
        QT_QPA_PLATFORM="offscreen",
        QT_QUICK_BACKEND="software",
        PYTHONUNBUFFERED="1",
    )
    if stage is not None:
        result["PYTHONPATH"] = os.pathsep.join((str(stage), str(stage / "src")))
    return result


def installed_pins(python: Path):
    command = (
        "import json; from importlib.metadata import distributions; "
        'print(json.dumps({d.metadata["Name"].lower().replace("_","-"):d.version for d in distributions()}))'
    )
    return json.loads(subprocess.check_output([str(python), "-I", "-c", command], text=True))


def prepare(repository: Path, output: Path, source_sha: str, harness_sha: str):
    require(
        subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repository, text=True).strip() == source_sha,
        "Source revision drift",
    )
    output.mkdir(parents=True)
    subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--outdir", str(output / "gpio")], cwd=repository, check=True
    )
    environment = dict(os.environ, PYCAB_BUILD_OUTDIR=str(output / NO_GPIO))
    subprocess.run([sys.executable, "scripts/build_nogpio.py", "--wheel"], cwd=repository, env=environment, check=True)
    project = tomllib.loads((repository / "pyproject.toml").read_text())["project"]
    inputs: dict = dict(
        source_sha=source_sha,
        harness_sha=harness_sha,
        phase_policy=POLICY,
        files=source_files(repository, source_sha),
        project=project,
        synthetic_fixtures=list(FIXTURES),
        python=sys.version,
        variants={},
    )
    for variant, distribution in VARIANTS.items():
        wheels = list((output / variant).glob("*.whl"))
        require(len(wheels) == 1, "Build must produce exactly one wheel per variant")
        wheel = wheels[0]
        with tempfile.TemporaryDirectory(prefix="pycab-voice-freeze-") as temporary:
            root = Path(temporary)
            venv.EnvBuilder(with_pip=True).create(root / "environment")
            python = root / "environment/bin/python"
            env = clean_environment(root / "home")
            subprocess.run(
                [
                    str(python),
                    "-I",
                    "-m",
                    "pip",
                    "--isolated",
                    "install",
                    str(wheel) + "[voice]",
                    "-r",
                    str(repository / "tests/requirements.txt"),
                ],
                env=env,
                cwd=root,
                check=True,
            )
            subprocess.run([str(python), "-I", "-m", "pip", "check"], env=env, cwd=root, check=True)
            pins = installed_pins(python)
        require("pytrain-mcp" in pins, "Voice extra was not installed")
        requirements = output / variant / "requirements.txt"
        requirements.write_text(
            "".join(
                f"{name}=={version}\n" for name, version in sorted(pins.items()) if name not in (distribution, "pip")
            )
        )
        inputs["variants"][variant] = dict(
            distribution=distribution,
            wheel=str(wheel.relative_to(output)),
            wheel_sha256=checksum(wheel),
            requirements=str(requirements.relative_to(output)),
            pins=pins,
        )
    write_json(output / "inputs.json", inputs)


def setup_variant(repository: Path, harness: Path, inputs_directory: Path, work: Path, output: Path, variant: str):
    inputs = json.loads((inputs_directory / "inputs.json").read_text())
    selected = inputs["variants"][variant]
    wheel = inputs_directory / selected["wheel"]
    require(checksum(wheel) == selected["wheel_sha256"], "Shared wheel hash mismatch")
    work.mkdir(parents=True, exist_ok=False)
    venv.EnvBuilder(with_pip=True).create(work / "environment")
    python = work / "environment/bin/python"
    home = work / "home"
    home.mkdir()
    env = clean_environment(home)
    subprocess.run(
        [
            str(python),
            "-I",
            "-m",
            "pip",
            "--isolated",
            "install",
            "-r",
            str(inputs_directory / selected["requirements"]),
        ],
        cwd=work,
        env=env,
        check=True,
    )
    subprocess.run(
        [str(python), "-I", "-m", "pip", "--isolated", "install", "--no-deps", str(wheel) + "[voice]"],
        cwd=work,
        env=env,
        check=True,
    )
    subprocess.run([str(python), "-I", "-m", "pip", "check"], cwd=work, env=env, check=True)
    pins = installed_pins(python)
    require(
        {k: v for k, v in pins.items() if k != "pip"} == {k: v for k, v in selected["pins"].items() if k != "pip"},
        "Frozen dependency environment drift",
    )
    package = (
        Path(
            subprocess.check_output(
                [str(python), "-I", "-c", "import pytrain_ui; print(pytrain_ui.__file__)"], text=True
            ).strip()
        )
        .resolve()
        .parent
    )
    stage = work / "stage"
    stage_support(repository, stage, package)
    # Overlay only this mode's support and explicit fixture repairs. Other
    # concurrent feature tests do not silently change the pinned source cohort.
    for name in ("tests/soak/installed.py", "tests/test_installed_soak.py", "tests/test_voice_bootstrap.py"):
        shutil.copyfile(harness / name, stage / name)
    receipts = output / variant / "origins"
    site = package.parent
    forbidden = [repository / "src/pytrain_ui", harness / "src/pytrain_ui"]
    (site / "_pycab_installed_origin_guard.py").write_text(
        guard_source(package, work / "environment", forbidden, receipts)
    )
    (site / "pycab_installed_origin_guard.pth").write_text("import _pycab_installed_origin_guard\n")
    dependencies = inputs["project"]["dependencies"]
    if variant == NO_GPIO:
        dependencies = [item.replace("pytrain-ogr ", "pytrain-ogr-nogpio ") for item in dependencies]
    probe = dict(
        checkout=str(repository),
        distribution=selected["distribution"],
        files=inputs["files"],
        requirements=dependencies + inputs["project"]["optional-dependencies"]["voice"],
        voice=True,
        native_voice=False,
    )
    manifest = work / "probe.json"
    write_json(manifest, probe)
    output.joinpath(variant).mkdir(parents=True, exist_ok=True)
    with (output / variant / "package-probe.log").open("w") as log:
        subprocess.run(
            [str(python), "-I", str(stage / "scripts/check_installed_wheel.py"), "--probe", str(manifest)],
            cwd=stage,
            env=clean_environment(home, stage),
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=60,
        )
    write_json(
        work / "environment.json",
        dict(
            variant=variant,
            python=str(python),
            stage=str(stage),
            package=str(package),
            pins=pins,
            python_version=sys.version,
            runner_image=os.environ.get("ImageVersion", "unknown"),
            inventory=inputs["files"],
            wheel_sha256=selected["wheel_sha256"],
            source_sha=inputs["source_sha"],
            harness_sha=inputs["harness_sha"],
        ),
    )


def origin_summary(directory: Path, phase: str, seed: int | None = None, hash_probe: int | None = None):
    rows = [json.loads(line) for path in directory.glob("*.jsonl") for line in path.read_text().splitlines()]
    rows = [row for row in rows if row["phase"] == phase]
    require(rows and any(row["kind"] == "bootstrap" for row in rows), "Missing process origin receipts")
    require(not any(row["kind"] == "denied" for row in rows), "An application import escaped its installed wheel")
    if seed is not None:
        # Nested runner regression fixtures deliberately start their own pytest
        # processes and seeds. The scheduled phase has no parent test context.
        bootstraps = [
            r for r in rows if r["kind"] == "bootstrap" and r.get("invocation") == "pytest" and not r.get("test")
        ]
        require(
            len(bootstraps) == 1
            and all(
                r.get("seed") == str(seed) and r.get("ignore_environment") == 0 and r.get("hash_probe") == hash_probe
                for r in bootstraps
            ),
            "Assigned hash seed was not applied by pytest",
        )
    require(
        any(row["kind"] == "installed" and row.get("module") == "pytrain_ui" for row in rows),
        "No installed application import witnessed",
    )
    return dict(
        processes=len({r["pid"] for r in rows}),
        installed_imports=sum(r["kind"] == "installed" for r in rows),
        synthetic_fixture_imports=sum(r["kind"] == "synthetic_fixture" for r in rows),
        denied_imports=0,
    )


def execute_phase(work: Path, output: Path, variant: str, phase_name: str, iteration: int, seed: int):
    settings = json.loads((work / "environment.json").read_text())
    # Only staged test support, never checkout application code, becomes importable.
    sys.path.insert(0, settings["stage"])
    from tests.soak import runner

    phase = next(p for p in runner.PHASES if p.name == phase_name)
    destination = output / variant
    destination.mkdir(parents=True, exist_ok=True)
    environment = clean_environment(work / "home", Path(settings["stage"]), phase_name)
    # Python hash seed uses the exact interpreter environment API.
    # noinspection SpellCheckingInspection
    environment["PYTHONHASHSEED"] = str(seed)
    hash_probe = int(
        subprocess.check_output(
            [settings["python"], "-c", 'print(hash("pycab-installed-soak"))'],
            cwd=settings["stage"],
            env=environment,
            text=True,
        ).strip()
    )
    command = [
        settings["python"],
        "-m",
        "pytest",
        *phase.arguments,
        f"--junitxml={destination / (phase_name + '.xml')}",
    ]
    execution = runner.execute(
        command, Path(settings["stage"]), environment, destination / (phase_name + ".log"), phase.timeout_seconds
    )
    raw = runner.junit_result(destination / (phase_name + ".xml"))
    result = dict(
        vars(phase),
        **execution,
        **raw,
        variant=variant,
        iteration=iteration,
        seed=seed,
        source_sha=settings["source_sha"],
        harness_sha=settings["harness_sha"],
        phase_policy=POLICY,
        python=sys.version,
        platform=sys.platform,
        environment=settings,
        hash_probe=hash_probe,
        command=command,
    )
    try:
        result["origins"] = origin_summary(destination / "origins", phase_name, seed, hash_probe)
    except (OSError, ValueError, AssertionError) as error:
        result["origin_error"] = str(error)
    try:
        expected = settings.get("inventory", {})
        for name, digest in expected.items():
            require(
                checksum(Path(settings["package"]) / name) == digest, "Installed file changed during tests: " + name
            )
    except (OSError, AssertionError) as error:
        result["integrity_error"] = str(error)
    result["status"] = (
        "passed"
        if runner.phase_is_clean(result) and not result.get("origin_error") and not result.get("integrity_error")
        else "failed"
    )
    write_json(destination / (phase_name + ".json"), result)
    print(json.dumps(dict(iteration=iteration, variant=variant, phase=phase_name, status=result["status"])), flush=True)
    return result["status"] == "passed"


def verify_report(directory: Path, report: dict, inputs: dict, golden: dict | None = None):
    from tests.soak import runner

    problems = []
    totals = Counter()
    rows = {}
    for phase in report["phases"]:
        key = (phase["variant"], phase["name"])
        expected = next(item for item in runner.PHASES if item.name == phase["name"])
        require(key not in rows, "Duplicate phase")
        rows[key] = phase
        raw = runner.junit_result(directory / phase["variant"] / (phase["name"] + ".xml"))
        for name in ("tests", "failures", "errors", "skipped", "failed_test_cases", "test_case_ids"):
            if raw[name] != phase.get(name):
                problems.append(f"{key}: raw JUnit {name} mismatch")
        if raw.get("report_error"):
            problems.append(f"{key}: {raw['report_error']}")
        for field in ("source_sha", "harness_sha"):
            if phase.get(field) != inputs[field]:
                problems.append(f"{key}: {field} drift")
        if phase.get("python") != inputs["python"] or phase.get("platform") != "linux":
            problems.append(f"{key}: unexpected interpreter/platform")
        selected = inputs["variants"][phase["variant"]]
        environment = phase["environment"]
        pins = {k: v for k, v in environment["pins"].items() if k != "pip"}
        if pins != {k: v for k, v in selected["pins"].items() if k != "pip"}:
            problems.append(f"{key}: dependency drift")
        if environment["wheel_sha256"] != selected["wheel_sha256"]:
            problems.append(f"{key}: wheel drift")
        if phase["arguments"] != list(expected.arguments) or phase["timeout_seconds"] != expected.timeout_seconds:
            problems.append(f"{key}: changed assertions/selection/deadline")
        if phase.get("phase_policy") != POLICY:
            problems.append(f"{key}: incorrect installed phase policy")
        if phase["status"] == "passed" and (
            not runner.phase_is_clean(phase) or phase.get("origin_error") or phase.get("integrity_error")
        ):
            problems.append(f"{key}: claimed pass masks failure")
        if golden is not None and sorted(raw["test_case_ids"]) != golden[key]:
            problems.append(f"{key}: qualification test cohort differs")
        try:
            origins = origin_summary(
                directory / phase["variant"] / "origins", phase["name"], phase["seed"], phase["hash_probe"]
            )
            if origins != phase.get("origins"):
                problems.append(f"{key}: raw import receipts differ")
        except (ValueError, OSError, AssertionError) as error:
            problems.append(f"{key}: {error}")
        totals.update({name: raw[name] for name in ("tests", "failures", "errors", "skipped")})
    return problems, dict(totals)


def qualification_cohorts(directory: Path, inputs: dict):
    golden = {}
    for path in directory.rglob("iteration.json"):
        report = json.loads(path.read_text())
        require(report["iteration"] == 0 and report["status"] == "passed", "Qualification did not pass")
        require(
            report["source_sha"] == inputs["source_sha"] and report["harness_sha"] == inputs["harness_sha"],
            "Qualification source/harness mismatch",
        )
        problems, _ = verify_report(path.parent, report, inputs)
        require(not problems and len(report["phases"]) == 2, "Incomplete or inconsistent qualification")
        for phase in report["phases"]:
            key = (phase["variant"], phase["name"])
            require(key not in golden, "Duplicate qualification phase")
            golden[key] = sorted(phase["test_case_ids"])
    require(set(golden) == {(v, p) for v in VARIANTS for p in ("units", "functional")}, "Missing full qualification")
    return golden


def finalize(
    inputs_directory: Path,
    output: Path,
    iteration: int,
    seed: int,
    variants: list[str],
    qualification: Path | None = None,
):
    inputs = json.loads((inputs_directory / "inputs.json").read_text())
    phases = []
    missing = []
    for variant in variants:
        for phase in ("units", "functional"):
            path = output / variant / (phase + ".json")
            if path.is_file():
                row = json.loads(path.read_text())
                require(row["iteration"] == iteration and row["seed"] == seed, "Wrong iteration or seed")
                phases.append(row)
            else:
                missing.append(f"{variant}/{phase}")
    result = dict(
        iteration=iteration,
        seed=seed,
        source_sha=inputs["source_sha"],
        harness_sha=inputs["harness_sha"],
        phase_policy=POLICY,
        voice=True,
        variants=variants,
        phases=phases,
        missing_phases=missing,
        finished_at=datetime.now(timezone.utc).isoformat(),
    )
    golden = qualification_cohorts(qualification, inputs) if qualification else None
    problems, totals = verify_report(output, result, inputs, golden)
    result.update(
        problems=problems,
        test_totals=totals,
        status="passed" if not missing and not problems and all(p["status"] == "passed" for p in phases) else "failed",
    )
    write_json(output / "iteration.json", result)
    return result["status"] == "passed"


def aggregate(inputs_directory: Path, directory: Path, output: Path, qualification: Path, expected: int):
    inputs = json.loads((inputs_directory / "inputs.json").read_text())
    require(1 <= expected <= 100, "Invalid expected iteration count")
    golden = qualification_cohorts(qualification, inputs)
    reports = {}
    problems = []
    totals = Counter()
    failures = Counter()
    for path in sorted(directory.rglob("iteration.json")):
        try:
            report = json.loads(path.read_text())
            index = report["iteration"]
            require(
                type(index) is int and 1 <= index <= expected and index not in reports, "Duplicate/invalid iteration"
            )
            require(
                report["source_sha"] == inputs["source_sha"] and report["harness_sha"] == inputs["harness_sha"],
                "Source/harness mismatch",
            )
            require(report["phase_policy"] == POLICY and report["voice"] is True, "Wrong installed voice policy")
            issues, raw_totals = verify_report(path.parent, report, inputs, golden)
            problems.extend(f"iteration {index}: {item}" for item in issues)
            require(len(report["phases"]) == 4 or report["status"] != "passed", "Incomplete passing iteration")
            totals.update(raw_totals)
            reports[index] = report
            for phase in report["phases"]:
                failures.update({row["id"] for row in phase["failed_test_cases"]})
        except (OSError, ValueError, KeyError, AssertionError, TypeError) as error:
            problems.append(f"{path}: {error}")
    missing = sorted(set(range(1, expected + 1)) - set(reports))
    passed = sorted(i for i, report in reports.items() if report["status"] == "passed")
    failed = sorted(set(reports) - set(passed))
    result = dict(
        source_sha=inputs["source_sha"],
        harness_sha=inputs["harness_sha"],
        phase_policy=POLICY,
        voice=True,
        expected_iterations=expected,
        reported_iterations=len(reports),
        passed_iterations=passed,
        failed_iterations=failed,
        missing_iterations=missing,
        problems=problems,
        test_totals=dict(totals),
        failed_test_counts=dict(failures),
        status="passed" if len(passed) == expected and not problems else "failed",
    )
    write_json(output / "summary.json", result)
    (output / "summary.md").write_text(
        f"# Installed-wheel voice soak\n\n{len(passed)}/{expected} passed; "
        f"{len(failed)} failed; {len(missing)} missing.\n\n"
        f"Source: `{inputs['source_sha']}`. Harness: `{inputs['harness_sha']}`.\n\n"
        f"Raw outcomes: {dict(totals)}. Skips are counted separately.\n"
    )
    print(json.dumps(result, indent=2), flush=True)
    return result["status"] == "passed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "setup", "execute", "phase", "finalize", "aggregate"))
    parser.add_argument("--repository", type=Path)
    parser.add_argument("--harness", type=Path)
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--qualification", type=Path)
    parser.add_argument("--reports", type=Path)
    parser.add_argument("--expected", type=int, default=100)
    parser.add_argument("--source-sha")
    parser.add_argument("--harness-sha")
    parser.add_argument("--variant", choices=tuple(VARIANTS))
    parser.add_argument("--phase", choices=("units", "functional"))
    parser.add_argument("--iteration", type=int, default=0)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    for name in ("repository", "harness", "inputs", "work", "output", "qualification", "reports"):
        if getattr(args, name) is not None:
            setattr(args, name, getattr(args, name).resolve())
    if args.command == "prepare":
        prepare(args.repository, args.output, args.source_sha, args.harness_sha)
    elif args.command == "setup":
        setup_variant(args.repository, args.harness, args.inputs, args.work, args.output, args.variant)
    elif args.command == "execute":
        return int(not execute_phase(args.work, args.output, args.variant, args.phase, args.iteration, args.seed))
    elif args.command == "phase":
        settings = json.loads((args.work / "environment.json").read_text())
        command = [
            settings["python"],
            "-I",
            __file__,
            "execute",
            "--work",
            str(args.work),
            "--output",
            str(args.output),
            "--variant",
            args.variant,
            "--phase",
            args.phase,
            "--iteration",
            str(args.iteration),
            "--seed",
            str(args.seed),
        ]
        return subprocess.call(
            command,
            cwd=settings["stage"],
            env=clean_environment(args.work / "home", Path(settings["stage"]), args.phase),
        )
    elif args.command == "aggregate":
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        return int(not aggregate(args.inputs, args.reports, args.output, args.qualification, args.expected))
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        return int(
            not finalize(
                args.inputs,
                args.output,
                args.iteration,
                args.seed,
                [args.variant] if args.variant else list(VARIANTS),
                args.qualification,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
