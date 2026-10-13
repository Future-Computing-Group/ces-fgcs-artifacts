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
