"""Preserve replay outputs in verified archives before reclaiming scratch space."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import tarfile
from typing import Any, BinaryIO


class HashingReader:
    def __init__(self, stream: BinaryIO) -> None:
        self.stream = stream
        self.hash = hashlib.sha256()

    def read(self, size: int) -> bytes:
        data = self.stream.read(size)
        self.hash.update(data)
        return data


def verify_archive(archive: Path) -> dict[str, dict[str, Any]]:
    actual: dict[str, dict[str, Any]] = {}
    expected = None
    with tarfile.open(archive, "r|gz") as stream:
        for member in stream:
            path = Path(member.name)
            if (not member.isfile() or path.is_absolute() or ".." in path.parts
                    or member.name in actual or "\\" in member.name):
                raise ValueError("Unsafe or duplicate runtime archive member")
            data = stream.extractfile(member)
            if data is None:
                raise ValueError("Archive member cannot be read")
            if member.name == "ARCHIVE_FILE_HASHES.json":
                if expected is not None:
                    raise ValueError("Duplicate archive inventory")
                expected = json.load(data)
            else:
                digest = hashlib.sha256()
                for block in iter(lambda: data.read(1024 * 1024), b""):
                    digest.update(block)
                actual[member.name] = {"bytes": member.size, "sha256": digest.hexdigest()}
    if not actual or actual != expected:
        raise ValueError("Runtime archive files differ from their inventory")
    return actual


def pack_directory(source: Path, destination: Path) -> dict[str, dict[str, Any]]:
    source = source.resolve(strict=True)
    if destination.resolve().is_relative_to(source):
        raise ValueError("Output archive must be outside its input directory")
    if destination.exists():
        raise FileExistsError(destination)
    paths = sorted(source.rglob("*"))
    if any(p.is_symlink() for p in paths):
        raise ValueError("Runtime output links are unsupported")
    files = [p for p in paths if p.is_file()]
    if not files or any(p.relative_to(source).as_posix() == "ARCHIVE_FILE_HASHES.json" for p in files):
        raise ValueError("Empty inputs or reserved archive inventory name")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".partial")
    if temporary.exists():
        raise FileExistsError(temporary)
    inventory: dict[str, dict[str, Any]] = {}
    try:
        with tarfile.open(temporary, "x:gz", compresslevel=1) as stream:
            for path in files:
                name = path.relative_to(source).as_posix()
                info = stream.gettarinfo(str(path), arcname=name)
                with path.open("rb") as data:
                    reader = HashingReader(data)
                    stream.addfile(info, reader)
                inventory[name] = {"bytes": info.size, "sha256": reader.hash.hexdigest()}
            encoded = json.dumps(inventory, sort_keys=True).encode()
            info = tarfile.TarInfo("ARCHIVE_FILE_HASHES.json")
            info.size = len(encoded)
            stream.addfile(info, io.BytesIO(encoded))
        if verify_archive(temporary) != inventory:
            raise ValueError("Verified archive does not match copied bytes")
        if destination.exists():
            raise FileExistsError(destination)
        temporary.rename(destination)
        destination.chmod(0o600)
        return inventory
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
