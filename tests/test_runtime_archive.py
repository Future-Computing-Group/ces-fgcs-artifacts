import io
from pathlib import Path
import tarfile

import pytest

from artifact_tools.runtime_archive import pack_directory, verify_archive


def test_archive_preserves_every_file_and_leaves_inputs(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "tasks.csv").write_text("TaskId\n1\n")
    (source / "receipt.json").write_text('{"status":"PASS"}')
    archive = tmp_path / "outputs.tar.gz"
    inventory = pack_directory(source, archive)
    assert verify_archive(archive) == inventory
    assert set(inventory) == {"tasks.csv", "receipt.json"}
    assert (source / "tasks.csv").read_text() == "TaskId\n1\n"
    with pytest.raises(FileExistsError):
        pack_directory(source, archive)


def test_link_rejected_before_archive_creation(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "link").symlink_to(tmp_path / "other")
    with pytest.raises(ValueError, match="links"):
        pack_directory(source, tmp_path / "outputs.tar.gz")
    assert not (tmp_path / "outputs.tar.gz").exists()


def test_missing_inventory_and_traversal_rejected(tmp_path: Path) -> None:
    for name in ["tasks.csv", "../escape"]:
        archive = tmp_path / "outputs.tar.gz"
        with tarfile.open(archive, "w:gz") as stream:
            member = tarfile.TarInfo(name)
            member.size = 3
            stream.addfile(member, io.BytesIO(b"abc"))
        with pytest.raises(ValueError):
            verify_archive(archive)


def test_archive_cannot_write_into_its_input_tree(tmp_path: Path) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "tasks.csv").write_text("data")
    with pytest.raises(ValueError, match="outside"):
        pack_directory(source, source / "outputs.tar.gz")
