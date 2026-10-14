from __future__ import annotations

import json
from pathlib import Path
import stat
from typing import Any
import zipfile

import pytest

import reproduce
from artifact_tools.candidate import sha256


def package(tmp_path: Path) -> tuple[Path, dict[str, Any]]:
    root = tmp_path / "candidate"
    root.mkdir()
    (root / "reproduce.py").write_text("print('synthetic runner')\n")
    (root / "data.txt").write_text("frozen")
    manifest = {"schema": "ces-publication-candidate/v1", "files": {
        name: {"bytes": (root / name).stat().st_size, "sha256": sha256(root / name)}
        for name in ("reproduce.py", "data.txt")}}
    (root / "manifest.json").write_text(json.dumps(manifest))
    (root / "seal.json").write_text(json.dumps({"manifestSha256": sha256(root / "manifest.json")}))
    archive = tmp_path / "package.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        for item in root.iterdir():
            stream.write(item, f"candidate/{item.name}")
    record = {"schema": "ces-artifact-entry/v1", "archive": {
        "filename": "package.zip", "root": "candidate", "bytes": archive.stat().st_size,
        "sha256": sha256(archive)}, "manifestSha256": sha256(root / "manifest.json"),
        "runnerSha256": sha256(root / "reproduce.py")}
    return archive, record


def test_prepare_and_cache_reuse(tmp_path: Path) -> None:
    archive, record = package(tmp_path)
    output = tmp_path / "cache"
    assert reproduce.prepare(output, archive, record)["status"] == "PASS"
    assert reproduce.prepare(output, None, record)["status"] == "PASS"
    (output / "data.txt").write_text("changed")
    with pytest.raises(ValueError, match="changed"):
        reproduce.prepare(output, None, record)


def test_archive_tamper_fails_before_extraction(tmp_path: Path) -> None:
    archive, record = package(tmp_path)
    with archive.open("ab") as stream:
        stream.write(b"changed")
    output = tmp_path / "cache"
    with pytest.raises(ValueError, match="pinned release"):
        reproduce.extract_zip(archive, output, record)
    assert not output.exists()


@pytest.mark.parametrize("name", ["../escape", "/absolute", "wrong/file", "candidate/../escape", "candidate/a\\b"])
def test_unsafe_zip_fails_before_install(tmp_path: Path, name: str) -> None:
    archive, record = package(tmp_path)
    with zipfile.ZipFile(archive, "a") as stream:
        stream.writestr(name, "invalid")
    record["archive"].update(bytes=archive.stat().st_size, sha256=sha256(archive))
    with pytest.raises(ValueError):
        reproduce.extract_zip(archive, tmp_path / "cache", record)
    assert not (tmp_path / "cache").exists()
    assert not list(tmp_path.glob(".ces-extract-*"))


def test_zip_link_and_duplicates_rejected(tmp_path: Path) -> None:
    archive, record = package(tmp_path)
    with zipfile.ZipFile(archive, "a") as stream:
        item = zipfile.ZipInfo("candidate/link")
        item.create_system = 3
        item.external_attr = (stat.S_IFLNK | 0o777) << 16
        stream.writestr(item, "/tmp/escape")
    record["archive"].update(bytes=archive.stat().st_size, sha256=sha256(archive))
    with pytest.raises(ValueError, match="links"):
        reproduce.extract_zip(archive, tmp_path / "cache", record)
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr("candidate/data.txt", "first")
        with pytest.warns(UserWarning):
            stream.writestr("candidate/data.txt", "second")
    record["archive"].update(bytes=archive.stat().st_size, sha256=sha256(archive))
    with pytest.raises(ValueError, match="duplicate"):
        reproduce.extract_zip(archive, tmp_path / "cache", record)


def test_unpinned_runner_rejected_even_with_resealed_manifest(tmp_path: Path) -> None:
    _, record = package(tmp_path)
    (tmp_path / "candidate/reproduce.py").write_text("print('different runner')")
    with pytest.raises(ValueError, match="reproduce.py"):
        reproduce.verified_bundle(tmp_path / "candidate", record)


def test_failed_staging_is_removed(tmp_path: Path) -> None:
    archive, record = package(tmp_path)
    record["manifestSha256"] = "0" * 64
    with pytest.raises(ValueError, match="manifest.json"):
        reproduce.extract_zip(archive, tmp_path / "cache", record)
    assert not (tmp_path / "cache").exists()
    assert not list(tmp_path.glob(".ces-extract-*"))


def test_missing_archive_is_explained(tmp_path: Path) -> None:
    _, record = package(tmp_path)
    with pytest.raises(ValueError, match="public download and DOI"):
        reproduce.prepare(tmp_path / "missing", None, record)


def test_prepare_does_not_execute_a_runner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    archive, record = package(tmp_path)
    monkeypatch.setattr(reproduce, "ROOT", tmp_path / "repo")
    monkeypatch.setattr(reproduce, "release_record", lambda: record)
    def refuse_execution(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("prepare must not execute a runner")
    monkeypatch.setattr(reproduce, "execute", refuse_execution)
    assert reproduce.main(["prepare", "--archive", str(archive), "--bundle-dir", str(tmp_path / "cache"),
                           "--work-dir", str(tmp_path / "outputs")]) == 0


def test_failed_verification_prevents_execution(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, record = package(tmp_path)
    monkeypatch.setattr(reproduce, "ROOT", tmp_path / "repo")
    monkeypatch.setattr(reproduce, "release_record", lambda: record)
    (tmp_path / "candidate/data.txt").write_text("changed")
    def refuse_execution(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("Unverified code must not run")
    monkeypatch.setattr(reproduce, "execute", refuse_execution)
    assert reproduce.main(["all", "--bundle-dir", str(tmp_path / "candidate"),
                           "--work-dir", str(tmp_path / "outputs")]) == 1


def test_repo_output_rejected_before_preparation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _, record = package(tmp_path)
    monkeypatch.setattr(reproduce, "ROOT", tmp_path / "repo")
    monkeypatch.setattr(reproduce, "release_record", lambda: record)
    assert reproduce.main(["all", "--bundle-dir", str(tmp_path / "candidate"),
                           "--work-dir", str(tmp_path / "repo/results")]) == 1


def test_release_record_rejects_unsafe_root(tmp_path: Path) -> None:
    _, record = package(tmp_path)
    record["archive"]["root"] = "../escape"
    path = tmp_path / "release.json"
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError):
        reproduce.release_record(path)


def test_disk_guard_prevents_partial_extraction(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    archive, record = package(tmp_path)
    from collections import namedtuple
    Usage = namedtuple("Usage", "total used free")
    monkeypatch.setattr(reproduce.shutil, "disk_usage", lambda path: Usage(100, 100, 0))
    with pytest.raises(OSError, match="GiB free"):
        reproduce.extract_zip(archive, tmp_path / "cache", record)
    assert not (tmp_path / "cache").exists()
    assert not list(tmp_path.glob(".ces-extract-*"))


def test_extraction_never_replaces_existing_inputs(tmp_path: Path) -> None:
    archive, record = package(tmp_path)
    output = tmp_path / "cache"
    output.mkdir()
    sentinel = output / "keep.txt"
    sentinel.write_text("existing")
    with pytest.raises(FileExistsError):
        reproduce.extract_zip(archive, output, record)
    assert sentinel.read_text() == "existing"


def test_execution_uses_arguments_and_no_shell(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[list[str], dict[str, Any]]] = []
    def capture(command: list[str], **kwargs: Any) -> None:
        calls.append((command, kwargs))
    monkeypatch.setattr(reproduce.subprocess, "run", capture)
    import argparse
    args = argparse.Namespace(command="all", work_dir=tmp_path / "output;one argument",
                              evidence_dir=tmp_path / "evidence with spaces", paper=True,
                              replay_rq2=True, java="java")
    reproduce.execute(args, tmp_path / "candidate with spaces")
    command, options = calls[0]
    assert str(args.work_dir) in command
    assert str(args.evidence_dir) in command
    assert "--paper" in command and "--replay-rq2" in command
    assert options["check"] is True
    assert "shell" not in options
    assert "PYTHONPATH" not in options["env"]


def test_stage_flags_are_not_silently_ignored() -> None:
    with pytest.raises(SystemExit) as error:
        reproduce.main(["verify", "--paper"])
    assert error.value.code == 2


@pytest.mark.parametrize("command", ["runtime-stage", "replay-rq1"])
def test_runtime_commands_require_external_directory(command: str, monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("Dependent work ran before argument validation")
    monkeypatch.setattr(reproduce, "stage_runtimes", forbidden)
    monkeypatch.setattr(reproduce.subprocess, "run", forbidden)
    argv = [command, "--work-dir", str(reproduce.ROOT)]
    if command == "runtime-stage":
        argv += ["--runtime-dir", "/unused"]
    with pytest.raises(SystemExit) as error:
        reproduce.main(argv)
    assert error.value.code == 2


def test_clean_submission_verifies_pinned_launcher_before_package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = tmp_path / 'repo'
    repo.mkdir()
    root = tmp_path / 'clean'
    root.mkdir()
    (root / 'reproduce.py').write_text('trusted reader source\n')
    files = {'reproduce.py': {'bytes': (root / 'reproduce.py').stat().st_size,
                             'sha256': reproduce.sha256(root / 'reproduce.py')}}
    (root / 'submission-manifest.json').write_text(json.dumps({'schema': 'ces-fgcs-submission/v1', 'files': files}))
    checksum = reproduce.sha256(root / 'submission-manifest.json')
    (root / 'submission-seal.json').write_text(json.dumps({'manifestSha256': checksum}))
    (repo / 'submission-release.json').write_text(json.dumps({
        'schema': 'ces-clean-submission-record/v1', 'manifestSha256': checksum,
        'launcherSha256': reproduce.sha256(root / 'reproduce.py')}))
    monkeypatch.setattr(reproduce, 'ROOT', repo)
    from artifact_tools import submission_launcher
    previous_root = submission_launcher.ROOT
    monkeypatch.setattr(submission_launcher, 'ROOT', previous_root)
    assert reproduce.main(['submission-verify', '--package-dir', str(root)]) == 0
    (root / 'reproduce.py').write_text('changed reader source\n')
    def forbidden() -> None:
        raise AssertionError('Dependent package verification ran with untrusted reader identity')
    monkeypatch.setattr(submission_launcher, 'verify', forbidden)
    assert reproduce.main(['submission-verify', '--package-dir', str(root)]) == 1


def test_clean_selection_tamper_stops_before_execution(tmp_path:Path):
    root=tmp_path/'clean';root.mkdir();(root/'reproduce.py').write_text('print("trusted")')
    (root/'submission-manifest.json').write_text('{}')
    selection={'schema':'ces-clean-submission-record/v1','manifestSha256':sha256(root/'submission-manifest.json'),'launcherSha256':sha256(root/'reproduce.py')}
    assert reproduce.selected_submission(root,selection)==root
    (root/'reproduce.py').write_text('print("modified")')
    with pytest.raises(ValueError,match='identity differs'):reproduce.selected_submission(root,selection)
