from pathlib import Path
import json
from typing import Any

import pytest

from artifact_tools.runtime_replay import digest, isolated_configuration, replay_case


def test_configuration_changes_only_operational_paths(tmp_path: Path) -> None:
    original = {"paths": {"outputFolder": "/old", "modelFolder": "/models", "settingsFolder": ""},
                "simulation": {"seed": 42}, "taskTrace": {"tasks": [{"taskId": 1}]}}
    result = isolated_configuration(original, tmp_path / "output", tmp_path / "models")
    assert original["paths"]["outputFolder"] == "/old"
    assert result["simulation"] == original["simulation"]
    assert result["taskTrace"] == original["taskTrace"]
    assert result["paths"]["settingsFolder"] == ""


def test_exact_output_and_input_preservation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = tmp_path / "original.json"
    config.write_text(json.dumps({"paths": {}, "simulation": {"seed": 42}}))
    before = config.read_bytes()
    expected = tmp_path / "expected.csv"
    expected.write_text("TaskId\n1\n")
    def run(command: list[str], **kwargs: Any) -> None:
        resolved = json.loads(Path(command[-1]).read_text())
        output = Path(resolved["paths"]["outputFolder"])
        output.mkdir()
        (output / "run_tasks.csv").write_bytes(expected.read_bytes())
        assert kwargs["check"] is True
        assert "shell" not in kwargs
    monkeypatch.setattr("artifact_tools.runtime_replay.subprocess.run", run)
    receipt = replay_case(config, digest(expected), tmp_path / "replay", ["java"], "classes:lib/*")
    assert receipt["status"] == "PASS" and config.read_bytes() == before
    with pytest.raises(FileExistsError):
        replay_case(config, digest(expected), tmp_path / "replay", ["java"], "classes:lib/*")


def test_changed_scientific_output_is_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config = tmp_path / "original.json"
    config.write_text(json.dumps({"paths": {}}))
    def run(command: list[str], **kwargs: Any) -> None:
        resolved = json.loads(Path(command[-1]).read_text())
        output = Path(resolved["paths"]["outputFolder"])
        output.mkdir()
        (output / "run_tasks.csv").write_text("changed")
    monkeypatch.setattr("artifact_tools.runtime_replay.subprocess.run", run)
    with pytest.raises(ValueError, match="differs"):
        replay_case(config, "0" * 64, tmp_path / "replay", ["java"], "classes:lib/*")


def test_missing_paths_fail_before_execution(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="explicit paths"):
        isolated_configuration({"simulation": {}}, tmp_path / "output", tmp_path / "models")
