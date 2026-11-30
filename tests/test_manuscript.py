import csv
import json
from pathlib import Path

import pytest

from manuscript import reproduce as paper


def test_manuscript_result_tables(tmp_path: Path) -> None:
    out = tmp_path / "tables"
    paper.run(out)

    def rows(name: str) -> list[dict[str, str]]:
        with (out / f"{name}.csv").open(newline="") as stream:
            return list(csv.DictReader(stream))

    primary = {r["workload"]: int(r["passes"]) for r in rows("server")
               if r["metric"] == "sojourn_q90" and r["model"] == "CES"}
    assert primary == {"image": 89, "scalar": 88, "compression": 90, "object-retrieval": 82}
    assert [int(r["tasks"]) for r in rows("rq2")] == [5817, 5817, 18282]
    assert len(rows("repeatability")) == 24
    assert sum(int(r["passes"]) for r in rows("network") if r["sharing"] == "weighted") == 300
    four = next(r for r in rows("spread") if r["workers"] == "4")
    assert [float(four[k]) for k in ("physical", "weighted", "equal")] == pytest.approx(
        [154.675856582, 145.45, 19.675])
    top = {r["role"]: round(float(r["wall_ratio_to_ces"]), 2) for r in rows("rq3")
           if r["devices"] == "30000"}
    assert top["pureedgesim"] == 19.93 and top["edgecloudsim"] == 371.99


def test_checksum_fails_before_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "checksums.json").write_text(json.dumps({"input.csv": "0" * 64}))
    (tmp_path / "input.csv").write_text("different bytes")
    monkeypatch.setattr(paper, "ROOT", tmp_path)
    output = tmp_path / "results"
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        paper.run(output)
    assert not output.exists()


def test_refuse_existing_output(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="fresh output"):
        paper.run(tmp_path)
