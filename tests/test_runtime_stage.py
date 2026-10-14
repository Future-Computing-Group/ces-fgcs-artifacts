import io
from pathlib import Path
import tarfile

import pytest

from artifact_tools.runtime_stage import extract_regular_files, stage_runtimes


def write_archive(path: Path, names: list[str], *, link: bool = False) -> None:
    with tarfile.open(path, "w:gz") as archive:
        for name in names:
            member = tarfile.TarInfo(name)
            if link:
                member.type = tarfile.SYMTYPE
                member.linkname = "/outside"
                archive.addfile(member)
            else:
                member.size = 4
                archive.addfile(member, io.BytesIO(b"data"))


def test_extract_restores_only_file_bytes(tmp_path: Path) -> None:
    archive = tmp_path / "inputs.tar.gz"
    write_archive(archive, ["inputs/config.json"])
    destination = tmp_path / "output"
    extract_regular_files(archive, destination)
    assert (destination / "inputs/config.json").read_bytes() == b"data"
    with pytest.raises(FileExistsError):
        extract_regular_files(archive, destination)


@pytest.mark.parametrize("names,link", [(["../outside"], False), (["/outside"], False),
                                        (["a", "a"], False), (["a"], True)])
def test_unsafe_archive_is_rejected(tmp_path: Path, names: list[str], link: bool) -> None:
    archive = tmp_path / "inputs.tar.gz"
    write_archive(archive, names, link=link)
    with pytest.raises(ValueError):
        extract_regular_files(archive, tmp_path / "output")
    assert not (tmp_path.parent / "outside").exists()


def test_identity_failure_does_not_create_stage(tmp_path: Path) -> None:
    record = tmp_path / "record.json"
    record.write_text('{"schema":"ces-recovered-runtimes/v1","files":{"missing":{"bytes":4,"sha256":"0"}}}')
    destination = tmp_path / "stage"
    with pytest.raises(ValueError):
        stage_runtimes(tmp_path, record, destination)
    assert not destination.exists()


def test_stage_checks_before_import(tmp_path: Path) -> None:
    import json
    from artifact_tools.runtime_stage import verify_stage
    from artifact_tools.candidate import sha256
    source = tmp_path/'controller.py'
    source.write_text('print("original")')
    manifest = tmp_path/'stage-inputs.json'
    manifest.write_text(json.dumps({'controller.py':sha256(source)}))
    (tmp_path/'staging-verification.json').write_text(json.dumps({'inputManifestSha256':sha256(manifest)}))
    verify_stage(tmp_path)
    source.write_text('print("changed")')
    with pytest.raises(ValueError):verify_stage(tmp_path)


def test_minimal_stage_failure_is_atomic(tmp_path: Path) -> None:
    from artifact_tools.runtime_stage import stage_paper
    destination=tmp_path/'new-stage'
    with pytest.raises(FileNotFoundError):stage_paper(tmp_path/'missing-package',destination)
    assert not destination.exists()


def test_stage_rejects_untracked_imports(tmp_path:Path) -> None:
    import json
    from artifact_tools.runtime_stage import verify_stage
    from artifact_tools.candidate import sha256
    source=tmp_path/'replay-inputs/source/controller.py';source.parent.mkdir(parents=True);source.write_text('trusted')
    manifest=tmp_path/'stage-inputs.json';manifest.write_text(json.dumps({'replay-inputs/source/controller.py':sha256(source)}))
    (tmp_path/'staging-verification.json').write_text(json.dumps({'inputManifestSha256':sha256(manifest)}))
    verify_stage(tmp_path)
    (source.parent/'untracked.py').write_text('untracked')
    with pytest.raises(ValueError,match='inventory differs'):verify_stage(tmp_path)
