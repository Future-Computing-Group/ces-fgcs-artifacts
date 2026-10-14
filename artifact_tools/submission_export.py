"""Create derived submission files without changing numeric measurements."""
from __future__ import annotations

import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
from typing import Any

TEXT_SUFFIXES = {'.json', '.jsonl', '.md', '.txt', '.log', '.out', '.err', '.py', '.sh', '.sbatch', '.xml', '.properties', '.yaml', '.yml', '.toml', '.tex', '.bib', '.svg'}
PRIVATE_MARKERS = re.compile(rb'/Users/namdo|/home/(?:vdo|ubuntu)(?:/|\b)|project_2018081|128\.214\.252\.4|eisim-roihu|rahtiapp\.fi|roihu\.csc\.fi|rahti\.csc\.fi')
CREDENTIALS = re.compile(rb'-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}|\bgh[pousr]_[A-Za-z0-9]{30,}')


def contains_credentials(data: bytes) -> bool:
    return any(p in data for p in (b'PRIVATE KEY', b'eyJ', b'ghp_', b'gho_', b'ghu_', b'ghs_', b'ghr_')) and CREDENTIALS.search(data) is not None


def contains_private(data: bytes) -> bool:
    return any(p in data for p in (b'/Users/', b'/home/', b'project_', b'128.214.', b'eisim-', b'rahti', b'roihu.csc.fi')) and PRIVATE_MARKERS.search(data) is not None


class CheckedReader:
    """Stream unchanged payloads without duplicating large CSV files on disk."""
    def __init__(self, source: Any, name: str) -> None:
        self.source, self.name = source, name
        self.hash = hashlib.sha256()
        self.carry = b''

    def read(self, size: int) -> bytes:
        data = self.source.read(size)
        inspected = self.carry + data
        if contains_credentials(inspected) or (Path(self.name).suffix == '.csv' and contains_private(inspected)):
            raise ValueError('Sensitive content in retained binary/CSV: ' + self.name)
        self.hash.update(data); self.carry = inspected[-512:]
        return data


def safe_name(name: str) -> str:
    value = PurePosixPath(name)
    if not name or value.is_absolute() or '..' in value.parts or str(value) != name or '\\' in name:
        raise ValueError('Unsafe export member')
    return name


def clean_text(text: str) -> str:
    """Replace operational identifiers; retain source attribution and numeric data."""
    text = re.sub(r'/Users/namdo(?:/Desktop/research/future-computing-group)?', './workspace', text)
    text = re.sub(r'/home/(?:vdo|ubuntu)(?=/|\b)', './workspace', text)
    text = text.replace('/scratch/project_2018081/vdo', './scratch').replace('/projappl/project_2018081', './project')
    text = text.replace('project_2018081', 'research-allocation')
    text = text.replace('128.214.252.4', 'measurement-host.invalid')
    text = text.replace('eisim-roihu', 'compute-host').replace('eisim-revision', 'research-workspace')
    for name in ('rahtiapp.fi', 'roihu.csc.fi', 'rahti.csc.fi'):
        text = text.replace(name, 'execution-host.invalid')
    return text


def transform(data: bytes, name: str) -> bytes:
    if CREDENTIALS.search(data):
        raise ValueError('Credential-like material requires explicit exclusion: ' + name)
    if Path(name).suffix == '.csv':
        if PRIVATE_MARKERS.search(data):
            raise ValueError('Private information in a measurement CSV requires a column-specific rule: ' + name)
        return data
    if Path(name).suffix not in TEXT_SUFFIXES:
        return data
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError:
        if PRIVATE_MARKERS.search(data):
            raise ValueError('Private information in undecodable text: ' + name)
        return data
    if Path(name).suffix == '.json':
        original = json.loads(text)
        def visit(value: Any) -> Any:
            if isinstance(value, str):
                return clean_text(value)
            if isinstance(value, list):
                return [visit(x) for x in value]
            if isinstance(value, dict):
                keys = [clean_text(k) for k in value]
                if len(keys) != len(set(keys)):
                    raise ValueError('Metadata cleanup would merge distinct keys')
                return {clean_text(k): visit(v) for k, v in value.items()}
            return value  # Numeric, boolean and null values are never transformed.
        cleaned = visit(original)
        if cleaned == original:
            return data
        output = (json.dumps(cleaned, separators=(',', ':'), ensure_ascii=False) + '\n').encode()
    else:
        output = clean_text(text).encode()
    if PRIVATE_MARKERS.search(output):
        raise ValueError('Unresolved private identifier: ' + name)
    return output


def finalize_metadata(records: dict[str, tuple[bytes, bytes]], extra_digests: dict[str, str] | None = None) -> dict[str, bytes]:
    """Update receipt hash references to derived bytes; reject cyclic dependencies."""
    output = {name: cleaned for name, (_, cleaned) in records.items()}
    for _ in range(32):
        mapping = dict(extra_digests or {})
        for name, (original, _) in records.items():
            before, after = hashlib.sha256(original).hexdigest(), hashlib.sha256(output[name]).hexdigest()
            if before in mapping and mapping[before] != after:
                raise ValueError('One original digest maps to inconsistent derived bytes')
            mapping[before] = after
        updated: dict[str, bytes] = {}
        for name, (_, cleaned) in records.items():
            if Path(name).suffix != '.json':
                updated[name] = cleaned
                continue
            def visit(value: Any) -> Any:
                if isinstance(value, str): return mapping.get(value, value)
                if isinstance(value, list): return [visit(x) for x in value]
                if isinstance(value, dict): return {k: visit(v) for k, v in value.items()}
                return value
            before = json.loads(cleaned); after = visit(before)
            updated[name] = cleaned if before == after else (json.dumps(after, separators=(',', ':'), ensure_ascii=False) + '\n').encode()
        if updated == output: return output
        output = updated
    raise ValueError('Receipt digest dependencies did not converge')


def export_archive(source: Path, destination: Path, *, expected_sha256: str,
                   exclusions: frozenset[str] = frozenset(), compression: int = 6) -> dict[str, Any]:
    """Stream a verified archive; normalize headers, preserve CSV bytes, inventory changes."""
    from artifact_tools.candidate import sha256
    if sha256(source) != expected_sha256:
        raise ValueError('Source archive differs from its pinned identity')
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + '.partial')
    inventory: dict[str, dict[str, Any]] = {}
    changed: dict[str, dict[str, Any]] = {}
    excluded: list[str] = []
    csv_count = 0
    seen: set[str] = set()
    metadata: dict[str, tuple[bytes, bytes, int]] = {}
    decoded_digests: dict[str, str] = {}
    try:
        with partial.open('xb') as raw, gzip.GzipFile(fileobj=raw, mode='wb', filename='', mtime=0, compresslevel=compression) as zipped, tarfile.open(fileobj=zipped, mode='w|', copybufsize=1024 * 1024) as target, tarfile.open(source, 'r|gz') as incoming:
            for member in incoming:
                name = safe_name(member.name.rstrip('/'))
                if name in seen:
                    raise ValueError('Duplicate source member')
                seen.add(name)
                if member.isdir():
                    continue
                if not member.isfile():
                    raise ValueError('Unsupported source link or special file')
                if name in exclusions or Path(name).name.startswith('._') or any(part in {'__MACOSX', '__pycache__'} for part in PurePosixPath(name).parts):
                    excluded.append(name)
                    continue
                if name == 'ARCHIVE_FILE_HASHES.json':
                    continue  # A new complete inventory is written below.
                stream = incoming.extractfile(member)
                if stream is None:
                    raise ValueError('Unreadable source member')
                if name.endswith('.json.gz'):
                    original = stream.read(); decoded = gzip.decompress(original); cleaned = transform(decoded, name[:-3])
                    output = original if decoded == cleaned else gzip.compress(cleaned, mtime=0)
                    info = tarfile.TarInfo(name); info.size = len(output); info.mode = 0o644
                    target.addfile(info, io.BytesIO(output))
                    before, after = hashlib.sha256(original).hexdigest(), hashlib.sha256(output).hexdigest()
                    inventory[name] = {'bytes': len(output), 'sha256': after}
                    decoded_digests[hashlib.sha256(decoded).hexdigest()] = hashlib.sha256(cleaned).hexdigest()
                    if before != after: changed[name] = {'originalSha256': before, 'derivedSha256': after}
                    continue
                if Path(name).suffix in TEXT_SUFFIXES:
                    data = stream.read()
                    metadata[name] = (data, transform(data, name), member.mode)
                    continue
                reader = CheckedReader(stream, name)
                info = tarfile.TarInfo(name); info.size = member.size; info.mode = 0o755 if member.mode & 0o111 else 0o644
                target.addfile(info, reader)
                inventory[name] = {'bytes': member.size, 'sha256': reader.hash.hexdigest()}
                if Path(name).suffix == '.csv': csv_count += 1
            finalized = finalize_metadata({n: (old, clean) for n, (old, clean, _) in metadata.items()}, {**decoded_digests, **{record['originalSha256']: record['derivedSha256'] for record in changed.values()}})
            for name, output in sorted(finalized.items()):
                original, _, mode = metadata[name]
                info = tarfile.TarInfo(name); info.size = len(output); info.mode = 0o755 if mode & 0o111 else 0o644
                target.addfile(info, io.BytesIO(output))
                before, after = hashlib.sha256(original).hexdigest(), hashlib.sha256(output).hexdigest()
                inventory[name] = {'bytes': len(output), 'sha256': after}
                if before != after: changed[name] = {'originalSha256': before, 'derivedSha256': after}
            data = json.dumps(inventory, sort_keys=True).encode()
            info = tarfile.TarInfo('ARCHIVE_FILE_HASHES.json'); info.size = len(data); info.mode = 0o644
            target.addfile(info, io.BytesIO(data))
        from artifact_tools.runtime_archive import verify_archive
        if verify_archive(partial) != inventory:
            raise ValueError('Export archive failed independent verification')
        if destination.exists(): raise FileExistsError(destination)
        destination.hardlink_to(partial); partial.unlink(); destination.chmod(0o600)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    return {'status': 'PASS', 'sourceArchiveSha256': expected_sha256, 'archiveSha256': sha256(destination),
            'bytes': destination.stat().st_size, 'files': len(inventory), 'byteIdenticalCsvFiles': csv_count,
            'changed': changed, 'excluded': excluded, 'scope': 'Derived metadata cleanup; numeric JSON values and every CSV byte preserved'}
