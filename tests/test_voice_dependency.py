#
#  PyCab-Qt: Qt cab and layout controls for Lionel TMCC and Legacy trains.
#
#  Copyright (c) 2024-2026 Dave Swindell <pytraininfo.gmail.com>
#
#  SPDX-FileCopyrightText: 2024-2026 Dave Swindell <pytraininfo.gmail.com>
#  SPDX-License-Identifier: LGPL-3.0-only
#
"""Shared voice support stays optional and uses a pinned shared release baseline."""

from pathlib import Path
import tomllib

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet


def test_shared_voice_dependency_is_optional_and_pinned():
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text())["project"]
    voice = [Requirement(item) for item in project["optional-dependencies"]["voice"]]
    assert len(voice) == 2
    dependency = next(item for item in voice if item.name == "pytrain-mcp")
    # The registry spelling below is required by the third-party distribution.
    # noinspection SpellCheckingInspection
    capture = next(item for item in voice if item.name == "sounddevice")
    assert capture.marker is not None
    assert capture.marker.evaluate({"sys_platform": "darwin"})
    assert not capture.marker.evaluate({"sys_platform": "linux"})
    assert dependency.name == "pytrain-mcp"
    assert dependency.specifier == SpecifierSet("==0.9.15")
    assert dependency.extras == {"openai", "local-voice"}
    # PyCab already supplies the platform's PyTrain distribution.
    assert "native" not in dependency.extras
    assert all(Requirement(item).name != "pytrain-mcp" for item in project["dependencies"])


def test_source_voice_requirements_match_optional_runtime_dependencies():
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text())["project"]
    runtime = {Requirement(item) for item in project["optional-dependencies"]["voice"]}
    source = {
        Requirement(line)
        for line in (root / "requirements-voice.txt").read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }
    build_tools = {item for item in source if item.name == "cmake"}
    assert len(build_tools) == 1
    assert source - build_tools == runtime
    build_tool = next(iter(build_tools))
    assert build_tool.marker is not None
    assert build_tool.marker.evaluate({"sys_platform": "darwin"})
    assert not build_tool.marker.evaluate({"sys_platform": "linux"})
    for name in ("requirements.txt", "requirements-nogpio.txt", "requirements-common.txt"):
        assert "requirements-voice.txt" not in (root / name).read_text()
