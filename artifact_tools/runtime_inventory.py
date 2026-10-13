"""Verify the privately recovered runtime payloads against their pinned identities."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from artifact_tools.candidate import safe_relative, sha256


def verify_inventory(root: Path, record: Path, expected_schema: str) -> dict[str, Any]:
    root = root.resolve(strict=True)
    inventory = json.loads(record.read_text())
    if (not isinstance(inventory, dict) or inventory.get("schema") != expected_schema
            or not isinstance(inventory.get("files"), dict) or not inventory["files"]):
        raise ValueError("Invalid runtime inventory")
    checked = []
    for name, identity in inventory["files"].items():
        if not isinstance(name, str) or not isinstance(identity, dict):
            raise ValueError("Invalid runtime identity")
        size, digest = identity.get("bytes"), identity.get("sha256")
        if (type(size) is not int or size <= 0 or not isinstance(digest, str)
                or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest)):
            raise ValueError("Invalid runtime size or SHA-256")
        path = root / safe_relative(name)
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root):
            raise ValueError(f"Missing or unsafe runtime payload: {name}")
        if path.stat().st_size != identity["bytes"] or sha256(path) != identity["sha256"]:
            raise ValueError(f"Runtime payload differs: {name}")
        checked.append(name)
    return {"status": "PASS", "checkedFiles": checked, "recordSha256": sha256(record)}


def verify_runtimes(root: Path, record: Path) -> dict[str, Any]:
    result = verify_inventory(root, record, "ces-recovered-runtimes/v1")
    return {"status": result["status"], "runtimeFiles": result["checkedFiles"],
            "recordSha256": result["recordSha256"],
            "scope": "Recovered runtime payload identity; replay results have separate receipts"}


def verify_private_package(root: Path, record: Path) -> dict[str, Any]:
    result = verify_inventory(root, record, "ces-private-publication-package/v1")
    return {"status": result["status"], "packageFiles": result["checkedFiles"],
            "recordSha256": result["recordSha256"],
            "scope": "Private package file identities; scientific verification scopes have separate receipts"}
