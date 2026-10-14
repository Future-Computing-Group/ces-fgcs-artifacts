#!/usr/bin/env python3
"""Verify and reproduce the frozen CES paper artifact package."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
from typing import Any
import zipfile

from artifact_tools.candidate import read, safe_relative, sha256, verify_bundle
from artifact_tools.runtime_inventory import verify_runtimes, verify_private_package
from artifact_tools.runtime_stage import stage_runtimes

ROOT = Path(__file__).resolve().parent


def release_record(path: Path = ROOT / "artifact-release.json") -> dict[str, Any]:
    record = read(path)
    if record.get("schema") != "ces-artifact-entry/v1":
        raise ValueError("Unsupported artifact release record")
    archive = record["archive"]
    safe_relative(archive["filename"])
    if len(safe_relative(archive["root"]).parts) != 1:
        raise ValueError("Archive root must be a single directory")
    for digest in (archive["sha256"], record["manifestSha256"], record["runnerSha256"]):
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("Invalid release SHA-256")
    if type(archive["bytes"]) is not int or archive["bytes"] <= 0:
        raise ValueError("Invalid archive size")
    return record


def verify_archive(path: Path, record: dict[str, Any]) -> None:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Artifact archive must be a regular file")
    identity = record["archive"]
    if path.stat().st_size != identity["bytes"] or sha256(path) != identity["sha256"]:
        raise ValueError("Archive differs from the pinned release; no extraction performed")


def verified_bundle(path: Path, record: dict[str, Any]) -> dict[str, Any]:
    if path.is_symlink() or not path.is_dir():
        raise ValueError("Bundle must be a regular directory")
    for name, expected in (("manifest.json", record["manifestSha256"]),
                           ("reproduce.py", record["runnerSha256"])):
        item = path / name
        if item.is_symlink() or not item.is_file() or sha256(item) != expected:
            raise ValueError(f"Bundle identity differs from release: {name}")
    # Verify every retained input before any bundled script can execute.
    return verify_bundle(path)


def extract_zip(archive: Path, destination: Path, record: dict[str, Any]) -> None:
    """Validate all members, extract to staging, then install a verified bundle."""
    verify_archive(archive, record)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    root_name = record["archive"]["root"]
    with zipfile.ZipFile(archive) as stream:
        members = stream.infolist()
        seen: set[str] = set()
        total = 0
        for member in members:
            name = member.filename.rstrip("/") if member.is_dir() else member.filename
            relative = safe_relative(name)
            kind = stat.S_IFMT(member.external_attr >> 16)
            if relative.parts[0] != root_name or name in seen:
                raise ValueError("Unexpected archive root or duplicate member")
            if kind not in (0, stat.S_IFDIR if member.is_dir() else stat.S_IFREG):
                raise ValueError("Archive links and special files are forbidden")
            if member.flag_bits & 1:
                raise ValueError("Encrypted archive members are unsupported")
            seen.add(name)
            total += member.file_size
        destination.parent.mkdir(parents=True, exist_ok=True)
        required = total + len(members) * 4096 + 256 * 1024**2
        if shutil.disk_usage(destination.parent).free < required:
            raise OSError(f"Bundle extraction needs about {required / 1024**3:.1f} GiB free")
        with tempfile.TemporaryDirectory(prefix=".ces-extract-", dir=destination.parent) as temporary:
            staging = Path(temporary)
            for member in members:
                name = member.filename.rstrip("/") if member.is_dir() else member.filename
                target = staging / safe_relative(name)
                if member.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with stream.open(member) as source, target.open("xb") as output:
                        shutil.copyfileobj(source, output, length=1024 * 1024)
                    target.chmod(0o755 if member.external_attr >> 16 & 0o111 else 0o644)
            bundle = staging / root_name
            verified_bundle(bundle, record)
            # Refuse an existing destination; never merge inputs or replace a cache.
            if destination.exists() or destination.is_symlink():
                raise FileExistsError(destination)
            bundle.rename(destination)


def prepare(bundle: Path, archive: Path | None, record: dict[str, Any]) -> dict[str, Any]:
    if archive is not None:
        verify_archive(archive, record)
    if not bundle.exists() and not bundle.is_symlink():
        if archive is None:
            raise ValueError("No bundle is available. Supply --archive PATH to the pinned candidate ZIP. "
                             "A public download and DOI have not yet been assigned.")
        extract_zip(archive, bundle, record)
    return verified_bundle(bundle, record)


def execute(args: argparse.Namespace, bundle: Path) -> None:
    command = [sys.executable, "-B", str(bundle / "reproduce.py"), args.command,
               "--bundle", str(bundle)]
    if args.work_dir is not None:
        command += ["--work-dir", str(args.work_dir.absolute())]
    if args.evidence_dir is not None:
        command += ["--evidence-dir", str(args.evidence_dir.absolute())]
    if args.paper:
        command.append("--paper")
    if args.replay_rq2:
        command.append("--replay-rq2")
    command += ["--java", args.java]
    environment = dict(os.environ)
    environment.pop("PYTHONPATH", None)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    subprocess.run(command, check=True, env=environment)


def selected_submission(package: Path, selection: dict[str, Any]) -> Path:
    package = package.resolve(strict=True)
    if selection.get("schema") != "ces-clean-submission-record/v1":
        raise ValueError("Invalid clean submission record")
    for filename, expected in (("submission-manifest.json", selection["manifestSha256"]),
                               ("reproduce.py", selection["launcherSha256"])):
        path = package / filename
        if path.is_symlink() or not path.is_file() or sha256(path) != expected:
            raise ValueError("Clean submission identity differs: " + filename)
    return package


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("status", "commands", "submission-verify", "runtime-verify", "runtime-stage", "private-package-verify", "replay-rq1", "prepare", "verify", "results",
                                            "figures", "paper", "all", "replay-rq2", "replay-rq3-native", "replay-rq3-comparison", "build-source"))
    parser.add_argument("--archive", type=Path, help="Local pinned publication ZIP")
    parser.add_argument("--bundle-dir", type=Path, help="Verified extracted bundle; kept outside this repository")
    parser.add_argument("--work-dir", type=Path, help="Fresh output directory outside the repository and bundle")
    parser.add_argument("--evidence-dir", type=Path, help="Reuse original evidence; all identities are checked")
    parser.add_argument("--paper", action="store_true", help="Compile the bundled manuscript with all")
    parser.add_argument("--replay-rq2", action="store_true", help="Replay six native cases with all")
    parser.add_argument("--java", default="java")
    parser.add_argument("--target", choices=("native", "docker", "kubernetes", "slurm"), default="native")
    parser.add_argument("--component", choices=("rq1", "rc25", "rq3", "eisim", "pureedgesim"))
    parser.add_argument("--javac", default="javac")
    parser.add_argument("--cell")
    parser.add_argument("--runtime-dir", type=Path, help="External directory containing the privately recovered runtime archives")
    parser.add_argument("--package-dir", type=Path, help="External privately assembled publication package")
    args = parser.parse_args(argv)
    try:
        record = release_record()
        if args.command == "status":
            print(json.dumps(record, indent=2))
            return 0
        if args.command == "commands":
            print((ROOT / "docs/COMMANDS.md").read_text())
            return 0
        delegated = {"verify", "all", "results", "figures", "paper", "replay-rq2", "runtime-verify",
                     "runtime-stage", "replay-rq1", "replay-rq3-native", "replay-rq3-comparison", "build-source"}
        if args.package_dir is not None and args.command in delegated:
            package = selected_submission(args.package_dir, read(ROOT / "submission-release.json"))
            command = [sys.executable, "-B", str(package / "reproduce.py"), args.command,
                       "--java", args.java, "--target", args.target, "--javac", args.javac]
            for option, value in (("--work-dir", args.work_dir), ("--evidence-dir", args.evidence_dir),
                                  ("--component", args.component), ("--cell", args.cell)):
                if value is not None: command += [option, str(value)]
            if args.paper: command.append("--paper")
            if args.replay_rq2: command.append("--replay-rq2")
            subprocess.run(command, check=True)
            return 0
        if args.command in {"replay-rq3-native", "replay-rq3-comparison", "build-source"}:
            parser.error("This command requires --package-dir for the selected clean submission")
        if args.command == "submission-verify":
            if args.package_dir is None:
                parser.error("--package-dir is required for submission-verify")
            package = selected_submission(args.package_dir, read(ROOT / "submission-release.json"))
            from artifact_tools import submission_launcher
            submission_launcher.ROOT = package
            print(json.dumps(submission_launcher.verify(), indent=2))
            return 0
        if args.command == "private-package-verify":
            if args.package_dir is None:
                parser.error("--package-dir is required for private-package-verify")
            print(json.dumps(verify_private_package(args.package_dir, ROOT / "private-package-manifest.json"), indent=2))
            return 0
        if args.command == "replay-rq1":
            if args.work_dir is None or args.work_dir.resolve().is_relative_to(ROOT) or ROOT.is_relative_to(args.work_dir.resolve()):
                parser.error("replay-rq1 requires --work-dir pointing to external verified staging")
            subprocess.run([sys.executable, "-B", "-m", "artifact_tools.replay_rq1",
                            "--root", str(args.work_dir.resolve())], check=True, cwd=ROOT)
            return 0
        if args.command in ("runtime-verify", "runtime-stage"):
            if args.runtime_dir is None:
                parser.error("--runtime-dir is required for runtime-verify")
            if args.command == "runtime-stage":
                if args.work_dir is None or args.work_dir.resolve().is_relative_to(ROOT) or ROOT.is_relative_to(args.work_dir.resolve()):
                    parser.error("runtime-stage requires a fresh --work-dir outside the repository")
                receipt = stage_runtimes(args.runtime_dir, ROOT / "runtime-manifest.json", args.work_dir)
            else:
                receipt = verify_runtimes(args.runtime_dir, ROOT / "runtime-manifest.json")
            print(json.dumps(receipt, indent=2))
            return 0
        if (args.paper or args.replay_rq2) and args.command != "all":
            parser.error("--paper and --replay-rq2 apply only to all; use the corresponding standalone command")
        if args.command in ("results", "figures", "paper", "all", "replay-rq2") and args.work_dir is None:
            parser.error("--work-dir is required for this command")
        bundle = (args.bundle_dir or ROOT.parent / "ces-artifact-cache" / record["archive"]["root"]).absolute()
        if bundle.resolve().is_relative_to(ROOT):
            raise ValueError("Keep the bundle outside the Git repository")
        if args.work_dir is not None:
            work = args.work_dir.resolve()
            if work.is_relative_to(ROOT) or ROOT.is_relative_to(work):
                raise ValueError("Work directory must be outside the repository and not its ancestor")
            if work.is_relative_to(bundle.resolve()) or bundle.resolve().is_relative_to(work):
                raise ValueError("Work directory must be outside the bundle and not its ancestor")
        receipt = prepare(bundle, args.archive, record)
        print(json.dumps({"bundle": str(bundle), **receipt}), flush=True)
        if args.command != "prepare" and (args.command != "verify" or args.work_dir is not None):
            execute(args, bundle)
        return 0
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        print(f"Reproduction stopped: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
