"""Recover versioned source files with atomic writes and checksum verification."""
from __future__ import annotations

import hashlib
import re
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO


@dataclass(frozen=True)
class SourceIdentity:
    sha256: str
    bytes: int

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            raise ValueError("Invalid source SHA-256")
        if type(self.bytes) is not int or self.bytes < 0:
            raise ValueError("Invalid source byte count")


def checked_copy(stream: BinaryIO, destination: Path, identity: SourceIdentity) -> None:
    """Never replace an existing file or leave an accepted partial download."""
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    temporary = destination.with_name(destination.name + ".partial")
    value = hashlib.sha256()
    size = 0
    created = False
    try:
        with temporary.open("xb") as output:
            created = True
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                size += len(block)
                if size > identity.bytes:
                    raise ValueError("Source download exceeds declared size")
                value.update(block)
                output.write(block)
        if size != identity.bytes or value.hexdigest() != identity.sha256:
            raise ValueError("Source download identity mismatch")
        # link() is an atomic, no-overwrite publication on the same filesystem.
        destination.hardlink_to(temporary)
    finally:
        if created:
            temporary.unlink(missing_ok=True)


def recover(url: str, destination: Path, identity: SourceIdentity) -> None:
    if not url.startswith("https://"):
        raise ValueError("Source recovery requires HTTPS")
    with urllib.request.urlopen(url, timeout=60) as response:
        if not response.url.startswith("https://"):
            raise ValueError("Source redirect left HTTPS")
        checked_copy(response, destination, identity)


def dsc_identities(text: str) -> dict[str, SourceIdentity]:
    """Read SHA-256 members of a signed or unsigned Debian source control file."""
    records: dict[str, SourceIdentity] = {}
    active = False
    for line in text.splitlines():
        if line == "Checksums-Sha256:":
            if active or records:
                raise ValueError("Repeated Debian SHA-256 section")
            active = True
        elif active and line.startswith(" "):
            fields = line.split()
            if len(fields) != 3:
                raise ValueError("Invalid Debian source checksum entry")
            digest, size, name = fields
            if Path(name).name != name or name in {".", ".."} or "\\" in name or name in records:
                raise ValueError("Unsafe or duplicate source filename")
            records[name] = SourceIdentity(digest, int(size))
        elif active:
            active = False
    if not records:
        raise ValueError("Debian source control lacks SHA-256 members")
    return records
