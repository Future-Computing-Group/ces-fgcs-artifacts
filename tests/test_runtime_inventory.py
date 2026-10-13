import hashlib
import json
from pathlib import Path

import pytest

from artifact_tools.runtime_inventory import verify_runtimes


def test_runtime_identity_and_tamper_detection(tmp_path: Path) -> None:
    artifact = tmp_path / "runtime.jar"
    artifact.write_bytes(b"original runtime")
    record = tmp_path / "record.json"
    record.write_text(json.dumps({"schema": "ces-recovered-runtimes/v1", "files": {
        "runtime.jar": {"bytes": artifact.stat().st_size,
                        "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest()}}}))
    assert verify_runtimes(tmp_path, record)["status"] == "PASS"
    artifact.write_bytes(b"changed runtime")
    with pytest.raises(ValueError, match="differs"):
        verify_runtimes(tmp_path, record)


def test_runtime_paths_cannot_escape(tmp_path: Path) -> None:
    record = tmp_path / "record.json"
    record.write_text(json.dumps({"schema": "ces-recovered-runtimes/v1", "files": {
        "../outside": {"bytes": 0, "sha256": "0" * 64}}}))
    with pytest.raises(ValueError):
        verify_runtimes(tmp_path, record)


def test_runtime_links_are_rejected(tmp_path: Path) -> None:
    original = tmp_path / "original"
    original.write_bytes(b"value")
    (tmp_path / "runtime.jar").symlink_to(original)
    record = tmp_path / "record.json"
    record.write_text(json.dumps({"schema": "ces-recovered-runtimes/v1", "files": {
        "runtime.jar": {"bytes": 5, "sha256": hashlib.sha256(b"value").hexdigest()}}}))
    with pytest.raises(ValueError, match="unsafe"):
        verify_runtimes(tmp_path, record)


@pytest.mark.parametrize("size,digest", [(True, "0" * 64), (-1, "0" * 64), (1, "invalid"), (1, "G" * 64)])
def test_invalid_identity_is_rejected(tmp_path: Path, size: object, digest: str) -> None:
    record = tmp_path / "record.json"
    record.write_text(json.dumps({"schema": "ces-recovered-runtimes/v1", "files": {
        "runtime.jar": {"bytes": size, "sha256": digest}}}))
    with pytest.raises(ValueError, match="Invalid runtime size"):
        verify_runtimes(tmp_path, record)


def test_private_package_identity_and_schema(tmp_path: Path) -> None:
    from artifact_tools.runtime_inventory import verify_private_package
    payload = tmp_path / "original-data.tar.gz"
    payload.write_bytes(b"original accepted data")
    record = tmp_path / "record.json"
    record.write_text(json.dumps({"schema": "ces-private-publication-package/v1", "files": {
        payload.name: {"bytes": payload.stat().st_size, "sha256": hashlib.sha256(payload.read_bytes()).hexdigest()}}}))
    assert verify_private_package(tmp_path, record)["packageFiles"] == [payload.name]
    with pytest.raises(ValueError, match="inventory"):
        verify_runtimes(tmp_path, record)
    payload.write_bytes(b"changed data")
    with pytest.raises(ValueError, match="differs"):
        verify_private_package(tmp_path, record)


def test_non_object_inventory_fails_cleanly(tmp_path: Path) -> None:
    record = tmp_path / "record.json"
    record.write_text("[]")
    with pytest.raises(ValueError, match="inventory"):
        verify_runtimes(tmp_path, record)
