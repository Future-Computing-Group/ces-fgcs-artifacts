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
            if name == "ARCHIVE_FILE_HASHES.json":
                continue  # Export inventory is independently verified; it is not a runtime input.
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
    minimal = json.loads(record.read_text()).get("profile") == "paper-minimal-native"
    binaries = ("rq3-scalability.jar",) if minimal else ("rc25.sif", "rq3-scalability.jar")
    required = (*INPUT_ARCHIVES, *(("rq3-control.tar.gz",) if minimal else ()), *binaries)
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
        for name in (*INPUT_ARCHIVES, *(("rq3-control.tar.gz",) if minimal else ())):
            extract_regular_files(root / name, stage)
        for name in binaries:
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


def stage_paper(package: Path, destination: Path) -> dict[str, Any]:
    """Atomically assemble native paper inputs; network dependencies stay external."""
    from artifact_tools.dependency_bootstrap import bootstrap
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.ces-paper-stage-', dir=destination.parent) as directory:
        work = Path(directory) / 'stage'
        receipt = stage_runtimes(package / 'runtimes', package / 'runtime-manifest.json', work)
        native = json.loads((package / 'bundle/NATIVE_RUNTIME.json').read_text())
        archive = package / 'bundle' / safe_relative(native['archive'])
        if sha256(archive) != native['archiveSha256']:
            raise ValueError('Historical CES archive differs')
        extract_regular_files(archive, work)
        if sha256(work / 'rc25-native/ces.jar') != native['files']['ces.jar']:
            raise ValueError('Historical CES JAR differs')
        for name in ('dependencies.lock.json', 'paper-replay-goldens.json'):
            shutil.copyfile(package / name, work / name)
        bootstrap(work / 'dependencies.lock.json', work / 'lib')
        inputs = {p.relative_to(work).as_posix(): sha256(p) for p in sorted(work.rglob('*'))
                  if p.is_file() and p.name != 'staging-verification.json'}
        (work / 'stage-inputs.json').write_text(json.dumps(inputs, indent=2) + '\n')
        receipt.update(stage=str(destination), profile='paper-minimal-native', libraries=5,
                       inputManifestSha256=sha256(work / 'stage-inputs.json'))
        (work / 'staging-verification.json').write_text(json.dumps(receipt, indent=2) + '\n')
        work.rename(destination)
    return receipt


def verify_stage(root: Path) -> None:
    """Check every staged source/config/class before importing campaign code."""
    receipt = json.loads((root / 'staging-verification.json').read_text())
    if sha256(root / 'stage-inputs.json') != receipt['inputManifestSha256']:
        raise ValueError('Stage input manifest differs')
    inputs = json.loads((root / 'stage-inputs.json').read_text())
    actual: set[str] = set()
    for prefix in {safe_relative(name).parts[0] for name in inputs}:
        base = root / prefix
        paths = [base, *base.rglob('*')] if base.is_dir() else [base]
        if any(path.is_symlink() for path in paths):
            raise ValueError('Staged input links are unsupported')
        actual.update(path.relative_to(root).as_posix() for path in paths if path.is_file())
    if actual != set(inputs):
        raise ValueError('Staged input inventory differs')
    for name, expected in inputs.items():
        path = root / safe_relative(name)
        if path.is_symlink() or sha256(path) != expected:
            raise ValueError('Staged input changed: ' + name)
