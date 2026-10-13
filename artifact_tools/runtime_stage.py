"""Stage pinned historical inputs in a fresh external directory."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import tarfile
import tempfile
from typing import Any

from artifact_tools.candidate import safe_relative, sha256
from artifact_tools.runtime_inventory import verify_runtimes

INPUT_ARCHIVES = ("rq1-original-classes-clean.tar.gz", "comparison.tar.gz", "rq1-replay-inputs.tar.gz", "replay-inputs.tar.gz")


def extract_regular_files(archive: Path, destination: Path) -> None:
    """Read tar files explicitly; never restore links, permissions or owner metadata."""
    seen: set[str] = set()
    with tarfile.open(archive, "r:gz") as stream:
        for member in stream:
            relative = safe_relative(member.name)
            name = relative.as_posix()
            if not member.isfile() or name in seen:
                raise ValueError("Unsafe or duplicate runtime input member")
            seen.add(name)
            target = destination / relative
            if target.exists():
                raise FileExistsError(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            source = stream.extractfile(member)
            if source is None:
                raise ValueError("Unreadable runtime input member")
            with source, target.open("xb") as output:
                shutil.copyfileobj(source, output)
            target.chmod(0o600)


def stage_runtimes(root: Path, record: Path, destination: Path) -> dict[str, Any]:
    verification = verify_runtimes(root, record)
    inventory = json.loads(record.read_text())["files"]
    required = (*INPUT_ARCHIVES, "rc25.sif", "rq3-scalability.jar")
    if any(name not in inventory for name in required):
        raise ValueError("Runtime inventory lacks required replay inputs")
    destination = destination.absolute()
    if destination.exists():
        raise FileExistsError(destination)
    if destination.resolve().is_relative_to(root.resolve()):
        raise ValueError("Replay staging must be outside recovered payloads")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ces-runtime-stage-", dir=destination.parent) as temporary:
        stage = Path(temporary) / "runtime"
        stage.mkdir(mode=0o700)
        for name in INPUT_ARCHIVES:
            extract_regular_files(root / name, stage)
        for name in ("rc25.sif", "rq3-scalability.jar"):
            shutil.copyfile(root / name, stage / name)
            if sha256(stage / name) != inventory[name]["sha256"]:
                raise ValueError("Copied runtime differs: " + name)
        cells = stage / "replay-inputs/comparison-inputs"
        for cell in sorted(cells.iterdir()):
            manifest = json.loads((cell / "runtime-manifest-sha256.json").read_text())
            for name, expected in manifest.items():
                relative = safe_relative(name)
                source = stage / "comparison" / relative
                if sha256(source) != expected:
                    raise ValueError("Comparison runtime differs: " + name)
                target = cell / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
        cases = json.loads((stage / "rq1-inputs/cases.json").read_text())
        if len(cases) != 9120 or len(list(cells.iterdir())) != 25:
            raise ValueError("Historical replay plan is incomplete")
        for case in cases:
            identity = safe_relative(case["id"] + ".json")
            if sha256(stage / "rq1-inputs/configs" / identity) != case["configSha256"]:
                raise ValueError("RQ1 configuration differs")
        receipt = {**verification, "stage": str(destination), "rq1Cases": len(cases), "comparisonCells": 25}
        (stage / "staging-verification.json").write_text(json.dumps(receipt, indent=2) + "\n")
        if destination.exists():
            raise FileExistsError(destination)
        stage.rename(destination)
    return receipt
