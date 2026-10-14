"""Single entry point for the frozen CES publication candidate.

Uses only the standard library until verified analysis/plotting tools run.
Never changes the sealed inputs or acquires new physical observations.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
from typing import Any, Mapping


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_new(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")


def safe_relative(name: str) -> Path:
    posix = PurePosixPath(name)
    if (not name or posix.is_absolute() or ".." in posix.parts
            or str(posix) != name or "\\" in name or ":" in name):
        raise ValueError(f"Unsafe relative path: {name}")
    return Path(*posix.parts)


def verify_bundle(root: Path) -> dict[str, Any]:
    root = root.resolve(strict=True)
    for name in ("manifest.json", "seal.json"):
        if (root / name).is_symlink():
            raise ValueError("Manifest and seal must be regular files")
    seal = read(root / "seal.json")
    if sha256(root / "manifest.json") != seal["manifestSha256"]:
        raise ValueError("Publication manifest differs from seal")
    manifest = read(root / "manifest.json")
    if manifest.get("schema") != "ces-publication-candidate/v1" or not manifest["files"]:
        raise ValueError("Invalid or empty publication inventory")
    paths = list(root.rglob("*"))
    if any(path.is_symlink() for path in paths):
        raise ValueError("Publication bundle cannot contain symlinks")
    actual = {p.relative_to(root).as_posix() for p in paths if p.is_file()}
    expected = set(manifest["files"]) | {"manifest.json", "seal.json"}
    if actual != expected:
        raise ValueError("Publication file inventory differs")
    for name, identity in manifest["files"].items():
        path = root / safe_relative(name)
        if not path.resolve(strict=True).is_relative_to(root):
            raise ValueError("Publication inventory escapes its root")
        if path.stat().st_size != identity["bytes"] or sha256(path) != identity["sha256"]:
            raise ValueError(f"Publication file changed: {name}")
    return {"status": "PASS", "files": len(manifest["files"]),
            "manifestSha256": seal["manifestSha256"],
            "scope": "Local candidate integrity; not a signature or public release"}


def safe_extract(archive: Path, destination: Path, expected_root: str) -> None:
    """Validate the complete inventory before writing any archive member."""
    safe_relative(expected_root)
    if destination.exists():
        raise FileExistsError(destination)
    with tarfile.open(archive, "r:gz") as stream:
        members = stream.getmembers()
        seen: set[str] = set()
        total = 0
        for member in members:
            name = member.name.rstrip("/") if member.isdir() else member.name
            relative = safe_relative(name)
            if relative.parts[0] != expected_root or name in seen:
                raise ValueError("Unexpected root or duplicate archive member")
            if not (member.isfile() or member.isdir()):
                raise ValueError("Archive links and special files are forbidden")
            seen.add(name)
            if member.isfile():
                total += member.size
        destination.parent.mkdir(parents=True, exist_ok=True)
        # Allow for filesystem blocks, directories and analysis output.
        required = total + len(members) * 4096 + 1024**3
        if shutil.disk_usage(destination.parent).free < required:
            raise OSError(f"Extraction needs approximately {required / 1024**3:.1f} GiB free")
        destination.mkdir()
        for member in members:
            relative = safe_relative(member.name.rstrip("/") if member.isdir() else member.name)
            target = destination / relative
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                source = stream.extractfile(member)
                if source is None:
                    raise ValueError("Unreadable archive member")
                with source, target.open("xb") as output:
                    shutil.copyfileobj(source, output, length=1024 * 1024)
                target.chmod(0o755 if member.mode & 0o111 else 0o644)


def run(command: list[str], *, cwd: Path, python_path: Path | None = None) -> None:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["MPLBACKEND"] = "Agg"
    env.pop("PYTHONPATH", None)
    if python_path is not None:
        env["PYTHONPATH"] = str(python_path)
    subprocess.run(command, cwd=cwd, env=env, check=True)


def work_root(root: Path, work: Path) -> Path:
    work = work.resolve()
    if work == root or work.is_relative_to(root) or root.is_relative_to(work):
        raise ValueError("Work directory must be outside the sealed bundle and not its ancestor")
    work.mkdir(parents=True, exist_ok=True)
    return work


def evidence_root(root: Path, work: Path, cached: Path | None = None) -> Path:
    release = read(root / "release.json")
    archive = root / safe_relative(release["evidenceArchive"])
    if sha256(archive) != release["evidenceArchiveSha256"]:
        raise ValueError("Original evidence archive changed")
    if cached is None:
        extracted = work / "inputs"
        if not extracted.exists():
            safe_extract(archive, extracted, release["evidenceRoot"])
        evidence = extracted / release["evidenceRoot"]
    else:
        evidence = cached.resolve(strict=True)
    verify_evidence_bootstrap(evidence, release["evidenceManifestSha256"])
    run([sys.executable, "-B", str(evidence / "scripts/verify_package.py"),
         "--package", str(evidence)], cwd=work)
    return evidence


def verify_evidence_bootstrap(evidence: Path, manifest_sha256: str) -> None:
    """Never execute a cached verifier before binding it to the original manifest."""
    manifest = evidence / "manifest.json"
    if manifest.is_symlink() or sha256(manifest) != manifest_sha256:
        raise ValueError("Cached evidence manifest differs from the original sealed identity")
    verifier = evidence / "scripts/verify_package.py"
    expected = read(manifest)["files"]["scripts/verify_package.py"]
    if verifier.is_symlink() or sha256(verifier) != expected:
        raise ValueError("Evidence verifier changed before bootstrap")


def compare_claims(reference: Mapping[str, Any], regenerated: Mapping[str, Any]) -> None:
    """Named endpoints identify rows; dict insertion order is not scientific data."""
    if set(reference) != set(regenerated):
        raise ValueError("Claim index fields differ")
    for key in reference:
        left, right = reference[key], regenerated[key]
        if key == "rq1":
            order = lambda row: (row["campaign"], row["domain"], row["endpoint"])
            for values in (left, right):
                if len({order(row) for row in values}) != len(values):
                    raise ValueError("Duplicate claim endpoint")
            left, right = sorted(left, key=order), sorted(right, key=order)
        if left != right:
            raise ValueError(f"Regenerated scientific claims differ: {key}")


def results(root: Path, work: Path, evidence: Path) -> None:
    analysis, rendered = work / "analysis", work / "tables"
    if analysis.exists() or rendered.exists():
        raise FileExistsError("Use a fresh work directory for a new result regeneration")
    run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "scripts",
         "-p", "test_*.py", "-v"], cwd=evidence)
    run([sys.executable, "-B", str(evidence / "scripts/reanalyse.py"),
         "--package", str(evidence), "--output", str(analysis)], cwd=work)
    verification = read(analysis / "verification.json")
    if verification["status"] != "PASS" or len(verification["experiments"]) != 11:
        raise ValueError("All eleven selected analyses must pass before rendering")
    run([sys.executable, "-B", str(evidence / "scripts/render_results.py"),
         "--analysis", str(analysis), "--output", str(rendered)], cwd=work)
    compare_claims(read(evidence / "manuscript-outputs/claims.json"), read(rendered / "claims.json"))
    write_new(work / "results-verification.json", {
        "status": "PASS", "experimentChecks": 11,
        "analysisVerificationSha256": sha256(analysis / "verification.json"),
        "claimsSha256": sha256(rendered / "claims.json"),
        "comparison": "Exact scientific values; RQ1 rows keyed by endpoint",
        "publicationManifestSha256": sha256(root / "manifest.json"),
        "scope": "Stored-data reanalysis; no simulation replay or physical acquisition"})


def figures(root: Path, work: Path, evidence: Path) -> None:
    receipt = read(work / "results-verification.json")
    if (receipt["status"] != "PASS"
            or receipt["publicationManifestSha256"] != sha256(root / "manifest.json")
            or receipt["analysisVerificationSha256"] != sha256(work / "analysis/verification.json")
            or receipt["claimsSha256"] != sha256(work / "tables/claims.json")):
        raise ValueError("Reanalysis receipt does not match this candidate and outputs")
    output = work / "figures"
    if output.exists():
        raise FileExistsError(output)
    tools = root / "presentation/tools"
    for script, subdir in [("plot_manuscript_evaluation.py", "evaluation_results_20261006"),
                           ("plot_rq3_comparison_advantages.py", "rq3_comparison_advantages_20261006")]:
        run([sys.executable, "-B", str(tools / script), "--evidence", str(evidence),
             "--output", str(output / subdir)], cwd=work, python_path=root / "presentation")
    # Every scientific plot consumed retained, hash-verified numerical evidence.
    write_new(work / "figures-verification.json", {
        "status": "PASS", "pdfCount": len(list(output.rglob("*.pdf"))),
        "files": {p.relative_to(output).as_posix(): sha256(p)
                  for p in sorted(output.rglob("*")) if p.is_file()},
        "note": "PDF/SVG bytes may vary with fonts and renderer; scientific data are verified"})


def paper(root: Path, work: Path) -> None:
    compiler = shutil.which("tectonic")
    if compiler is None:
        raise RuntimeError("Install Tectonic to compile the manuscript snapshot")
    output = work / "paper"
    output.mkdir(exist_ok=False)
    run([compiler, "main.tex", "--outdir", str(output), "--keep-logs",
         "--keep-intermediates"], cwd=root / "manuscript")
    if not (output / "main.pdf").is_file():
        raise RuntimeError("Compiler did not produce main.pdf")
    write_new(work / "paper-verification.json", {
        "status": "COMPILED", "pdfSha256": sha256(output / "main.pdf"),
        "note": "Draft snapshot; compilation does not establish final editorial or visual approval"})


def replay_rq2(root: Path, work: Path, evidence: Path, java: str, target: str = "native") -> None:
    if target not in {"native", "docker", "kubernetes", "slurm"}:
        raise ValueError("Invalid RQ2 target")
    identity_path = root / "NATIVE_RUNTIME.json"
    if not identity_path.is_file():
        raise RuntimeError("This candidate does not contain the original RQ2 native runtime")
    identity = read(identity_path)
    original_start = evidence / "rq2/execution-reproducibility/native/start.json"
    if sha256(original_start) != identity["originalStartReceiptSha256"]:
        raise ValueError("Native runtime origin receipt differs")
    archive = root / safe_relative(identity["archive"])
    if sha256(archive) != identity["archiveSha256"]:
        raise ValueError("Native runtime archive changed")
    extracted = work / "runtime-inputs"
    if not extracted.exists():
        safe_extract(archive, extracted, identity["root"])
    runtime = extracted / identity["root"]
    if identity.get("externalDependencies"):
        sys.path.insert(0, str(root.parent))
        from artifact_tools.dependency_bootstrap import bootstrap
        lock = root.parent / "dependencies.lock.json"
        bootstrap(lock, runtime / "lib")
        expected = {**identity["files"], **{"lib/" + item["name"]: item["sha256"] for item in read(lock)["files"]}}
        verify_runtime(runtime, expected)
    else:
        verify_runtime(runtime, identity["files"])
    java_path = shutil.which(java)
    if java_path is None:
        raise RuntimeError("A Java runtime is required for RQ2 replay")
    output = work / ("rq2-" + target + "-replay")
    if output.exists():
        raise FileExistsError(output)
    runner = evidence / "software/campaign/commands/run_rq2_configuration_breadth_rc25.py"
    control = evidence / "rq2/execution-reproducibility/control"
    classpath = f"{runtime / 'ces.jar'}{os.pathsep}{runtime / 'lib'}/*"
    run([sys.executable, "-B", str(runner), "--control", str(control), "--output", str(output),
         "--target", target, "--java", java_path, "--classpath", classpath], cwd=work)
    complete = read(output / "complete.json")
    if complete.get("status") != "completed" or complete.get("runs") != 6:
        raise ValueError("All six native replay runs must complete")
    checks = []
    for case in read(control / "protocol.json")["cases"]:
        for repetition in range(2):
            name = f"{case['id']}-r{repetition}"
            actual = read(output / name / "receipt.json")
            original = read(evidence / "rq2/execution-reproducibility" / target / name / "receipt.json")
            if actual["tasks"] != original["tasks"] or set(actual["scientificFiles"]) != set(original["scientificFiles"]):
                raise ValueError("Replay task count or scientific output roles differ")
            for role, record in actual["scientificFiles"].items():
                path = output / name / safe_relative(record["path"])
                if sha256(path) != record["sha256"] or record["sha256"] != original["scientificFiles"][role]["sha256"]:
                    raise ValueError(f"Replay scientific output differs: {name}/{role}")
            checks.append({"run": name, "tasks": actual["tasks"], "matchedFiles": 4})
    write_new(work / ("rq2-" + target + "-replay-verification.json" if target != "native" else "rq2-replay-verification.json"), {
        "status": "PASS", "runs": checks, "exactScientificFileMatches": 24,
        "runtimeArchiveSha256": identity["archiveSha256"],
        "actualJavaVersion": read(output / "start.json")["javaVersion"],
        "target": target,
        "scope": "Six fresh runs of three original configurations on the stated target; validation only",
        "runtimeIdentityNote": "Frozen start receipt retains the historical protocol image pin; this is not the identity of a newly built container"})


def verify_runtime(runtime: Path, inventory: Mapping[str, str]) -> None:
    paths = list(runtime.rglob("*"))
    if any(path.is_symlink() for path in paths):
        raise ValueError("Native runtime cannot contain symlinks")
    actual = {p.relative_to(runtime).as_posix() for p in paths if p.is_file()}
    if not inventory or actual != set(inventory):
        raise ValueError("Native runtime inventory differs")
    for name, digest in inventory.items():
        if sha256(runtime / safe_relative(name)) != digest:
            raise ValueError("Extracted native runtime changed")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("verify", "results", "figures", "paper", "all", "commands", "replay-rq2"))
    parser.add_argument("--bundle", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--work-dir", type=Path)
    parser.add_argument("--paper", action="store_true", help="Also compile the manuscript with all")
    parser.add_argument("--java", default="java", help="Java executable or verified transport adapter")
    parser.add_argument("--target", choices=("native", "docker", "kubernetes", "slurm"), default="native")
    parser.add_argument("--evidence-dir", type=Path,
                        help="Reuse an existing original evidence directory; all identities/files are still verified")
    parser.add_argument("--replay-rq2", action="store_true", dest="include_rq2_replay",
                        help="Also perform six native simulation runs with all")
    args = parser.parse_args()
    root = args.bundle.resolve(strict=True)
    print(json.dumps(verify_bundle(root)), flush=True)
    if args.command == "commands":
        print((root / "COMMANDS.md").read_text())
        return
    if args.command == "verify" and args.work_dir is None:
        return
    if args.work_dir is None:
        parser.error("--work-dir is required; choose a directory outside the bundle")
    work = work_root(root, args.work_dir)
    if args.command == "paper":
        paper(root, work)
        return
    evidence = evidence_root(root, work, args.evidence_dir)
    if args.command == "replay-rq2":
        replay_rq2(root, work, evidence, args.java, args.target)
        return
    if args.command in ("results", "all"):
        results(root, work, evidence)
    if args.command in ("figures", "all"):
        figures(root, work, evidence)
    if args.command == "all" and args.paper:
        paper(root, work)
    if args.command == "all" and args.include_rq2_replay:
        replay_rq2(root, work, evidence, args.java, args.target)


if __name__ == "__main__":
    main()
