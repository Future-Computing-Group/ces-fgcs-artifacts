"""Replay a retained Java configuration without modifying sealed inputs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
from typing import Any


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def isolated_configuration(source: dict[str, Any], output: Path, models: Path) -> dict[str, Any]:
    """Change only operational output/model paths, preserving scientific fields."""
    copied = json.loads(json.dumps(source))
    if not isinstance(copied.get("paths"), dict):
        raise ValueError("A retained configuration must contain explicit paths")
    copied["paths"].update(outputFolder=str(output), modelFolder=str(models))
    return copied


def replay_case(config: Path, expected_sha256: str, destination: Path,
                command_prefix: list[str], classpath: str, *, timeout: int = 120) -> dict[str, Any]:
    if destination.exists():
        raise FileExistsError(destination)
    source_hash = digest(config)
    source = json.loads(config.read_text())
    destination.mkdir(parents=True)
    resolved = destination / "config.json"
    resolved.write_text(json.dumps(isolated_configuration(source, destination / "output", destination / "models")))
    command = [*command_prefix, "-cp", classpath, "fi.oulu.fcg.ces.Main", "--config", str(resolved)]
    with (destination / "execution.log").open("x") as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=timeout)
    ledgers = list((destination / "output").rglob("*_tasks.csv"))
    if len(ledgers) != 1:
        raise ValueError("Replay must emit exactly one task ledger")
    actual_hash = digest(ledgers[0])
    if actual_hash != expected_sha256:
        raise ValueError("Replay task ledger differs from retained scientific output")
    receipt = {"status": "PASS", "configSha256": source_hash, "expectedLedgerSha256": expected_sha256,
               "actualLedgerSha256": actual_hash, "command": command,
               "comparison": "Exact retained task-ledger bytes; no acceptance tolerance changed"}
    (destination / "verification.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt
