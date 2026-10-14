from __future__ import annotations
import hashlib
import io
from pathlib import Path

import pytest

from artifact_tools.source_recovery import SourceIdentity, checked_copy, dsc_identities


def test_atomic_verified_source(tmp_path: Path) -> None:
    path = tmp_path / "source.tar"
    checked_copy(io.BytesIO(b"source"), path, SourceIdentity(hashlib.sha256(b"source").hexdigest(), 6))
    assert path.read_bytes() == b"source"
    assert not path.with_name("source.tar.partial").exists()
    with pytest.raises(FileExistsError):
        checked_copy(io.BytesIO(b"source"), path, SourceIdentity(hashlib.sha256(b"source").hexdigest(), 6))


@pytest.mark.parametrize("content", [b"changed", b"", b"source plus extra"])
def test_bad_source_does_not_survive(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "source.tar"
    with pytest.raises(ValueError):
        checked_copy(io.BytesIO(content), path, SourceIdentity(hashlib.sha256(b"source").hexdigest(), 6))
    assert list(tmp_path.iterdir()) == []


def test_source_control_checksums() -> None:
    value = "a" * 64
    assert dsc_identities(f"Checksums-Sha256:\n {value} 12 foo.tar.xz\n") == {
        "foo.tar.xz": SourceIdentity(value, 12)}


@pytest.mark.parametrize("name", ["../x", "/x", "a\\b", ".."])
def test_bad_source_member(name: str) -> None:
    with pytest.raises(ValueError):
        dsc_identities("Checksums-Sha256:\n " + "a" * 64 + " 12 " + name)
