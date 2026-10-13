from pathlib import Path

import pytest

from artifact_tools.replay_rq1 import verify_inputs


def test_changed_plan_is_rejected_before_execution(tmp_path: Path) -> None:
    folder = tmp_path / "rq1-inputs"
    folder.mkdir()
    (folder / "cases.json").write_text("[]")
    with pytest.raises(ValueError, match="identity differs"):
        verify_inputs(tmp_path)
