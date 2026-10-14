"""Read installed Debian package metadata from a Docker save without extraction."""
from __future__ import annotations

import io
import hashlib
import json
import posixpath
import tarfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any


def debian_records(text: str) -> list[dict[str, str]]:
    records: list[dict[str, str]] = []
    current: dict[str, str] = {}
    field = ""
    for line in [*text.splitlines(), ""]:
        if not line:
            if current:
                records.append(current)
            current, field = {}, ""
        elif line.startswith((" ", "\t")):
            if not field:
                raise ValueError("Debian continuation without a field")
            current[field] += "\n" + line[1:]
        else:
            field, separator, value = line.partition(":")
            if not separator or field in current:
                raise ValueError("Invalid or duplicate Debian field")
            current[field] = value.strip()
    return records


def safe_name(name: str) -> str:
    while name.startswith("./"):
        name = name[2:]
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError("Unsafe container archive path")
    return path.as_posix()


def selected(name: str) -> bool:
    return name in {"var/lib/dpkg/status", "etc/os-release", "opt/java/openjdk/release"} or name.startswith("opt/java/openjdk/legal/") or (
        name.startswith("usr/share/doc/") and name.endswith("/copyright")
    )


def container_metadata(archive: Path) -> dict[str, Any]:
    """Apply layer order and whiteouts to selected metadata; never execute the image."""
    layers: dict[str, list[tuple[str, str, bytes | str]]] = {}
    jar_layers: dict[str, dict[str, Any]] = {}
    manifest: list[dict[str, Any]] | None = None
    with tarfile.open(archive, "r|*") as outer:
        for member in outer:
            name = safe_name(member.name)
            if not member.isfile():
                continue
            stream = outer.extractfile(member)
            assert stream is not None
            if name == "manifest.json":
                if manifest is not None or member.size > 1_000_000:
                    raise ValueError("Invalid Docker manifest")
                manifest = json.loads(stream.read())
            elif name.endswith("/layer.tar"):
                operations: list[tuple[str, str, bytes | str]] = []
                layer_jars: dict[str, Any] = {}
                with tarfile.open(fileobj=stream, mode="r|") as layer:
                    for entry in layer:
                        target = safe_name(entry.name)
                        if PurePosixPath(target).name.startswith(".wh."):
                            operations.append((target, "whiteout", ""))
                        elif entry.isfile() and target.endswith(".jar"):
                            if entry.size > 200_000_000:
                                raise ValueError("Excessive JAR size")
                            content = layer.extractfile(entry)
                            assert content is not None
                            binary = content.read()
                            with zipfile.ZipFile(io.BytesIO(binary)) as jar:
                                names = jar.namelist()
                                notices = [n for n in names if any(t in n.upper() for t in ("LICENSE", "COPYING", "NOTICE", "COPYRIGHT"))]
                            layer_jars[target] = {"sha256": hashlib.sha256(binary).hexdigest(),
                                                   "bytes": len(binary), "embeddedNotices": notices}
                        elif selected(target) or ((entry.issym() or entry.islnk()) and target.startswith("usr/share/doc/")):
                            if entry.isfile():
                                if entry.size > 10_000_000:
                                    raise ValueError("Excessive container metadata size")
                                content = layer.extractfile(entry)
                                assert content is not None
                                operations.append((target, "file", content.read()))
                            elif entry.issym() or entry.islnk():
                                link = (entry.linkname.lstrip("/") if entry.islnk() or entry.linkname.startswith("/")
                                        else posixpath.join(posixpath.dirname(target), entry.linkname))
                                operations.append((target, "link", safe_name(posixpath.normpath(link))))
                if name in layers:
                    raise ValueError("Duplicate Docker layer")
                layers[name] = operations
                jar_layers[name] = layer_jars
    if not isinstance(manifest, list) or len(manifest) != 1:
        raise ValueError("Expected one Docker image")
    view: dict[str, tuple[str, bytes | str]] = {}
    jars: dict[str, Any] = {}
    ordered = manifest[0]["Layers"]
    if len(set(ordered)) != len(ordered):
        raise ValueError("Repeated Docker layer")
    for layer_name in ordered:
        operations = layers[safe_name(layer_name)]
        # Whiteouts remove lower-layer entries, not new files in the same layer.
        for target, kind, _ in operations:
            if kind != "whiteout":
                continue
            parent, leaf = posixpath.split(target)
            erased = parent if leaf == ".wh..wh..opq" else posixpath.join(parent, leaf[4:])
            for existing in list(view):
                if existing == erased or existing.startswith(erased + "/") or not erased:
                    del view[existing]
            for existing in list(jars):
                if existing == erased or existing.startswith(erased + "/") or not erased:
                    del jars[existing]
        for target, kind, value in operations:
            if kind != "whiteout":
                view[target] = kind, value
        jars.update(jar_layers[safe_name(layer_name)])

    def resolve(name: str) -> bytes | None:
        seen: set[str] = set()
        while True:
            if name in seen:
                raise ValueError("Container metadata link cycle")
            seen.add(name)
            if name in view:
                kind, value = view[name]
                if kind == "file":
                    assert isinstance(value, bytes)
                    return value
                assert isinstance(value, str)
                name = value
                continue
            parents = list(PurePosixPath(name).parents)
            for parent in parents:
                entry = view.get(parent.as_posix())
                if entry is not None and entry[0] == "link":
                    value = entry[1]
                    assert isinstance(value, str)
                    name = safe_name(posixpath.join(value, PurePosixPath(name).relative_to(parent).as_posix()))
                    break
            else:
                return None

    status = resolve("var/lib/dpkg/status")
    if status is None:
        raise ValueError("Container lacks installed-package database")
    packages = []
    notices: dict[str, str] = {}
    for record in debian_records(status.decode("utf-8")):
        if record.get("Status") != "install ok installed":
            continue
        package, version = record["Package"], record["Version"]
        source = record.get("Source", package)
        notice_name = "usr/share/doc/" + package + "/copyright"
        notice = resolve(notice_name)
        if notice is not None:
            notices[notice_name] = notice.decode("utf-8", errors="replace")
        packages.append({"package": package, "version": version,
                         "source": source, "copyrightPath": notice_name,
                         "copyrightPresent": notice is not None})
    for name in view:
        if name.startswith("opt/java/openjdk/legal/"):
            content = resolve(name)
            if content is not None:
                notices[name] = content.decode("utf-8", errors="replace")
    return {"packages": packages, "notices": notices, "jars": jars,
            "javaRelease": (resolve("opt/java/openjdk/release") or b"").decode("utf-8"),
            "osRelease": (resolve("etc/os-release") or b"").decode("utf-8"),
            "scope": "Installed Debian packages and retained copyright files; not a complete inventory of manually copied software"}
