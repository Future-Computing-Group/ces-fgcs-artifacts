"""Download the frozen paper's Java libraries into a verified external cache."""
from __future__ import annotations
import argparse, hashlib, json, ssl, urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from artifact_tools.source_recovery import SourceIdentity, checked_copy

def read_lock(path: Path) -> list[dict[str, Any]]:
    record = json.loads(path.read_text())
    if record.get('schema') != 'ces-paper-dependencies/v1' or not record.get('files'):
        raise ValueError('Invalid dependency lock')
    names: set[str] = set()
    for item in record['files']:
        name, url = item['name'], urlsplit(item['url'])
        if (not name.endswith('.jar') or Path(name).name != name or '\\' in name
                or name in names or url.scheme != 'https' or not url.hostname
                or url.username is not None or url.password is not None or url.fragment):
            raise ValueError('Unsafe or duplicate dependency')
        SourceIdentity(item['sha256'], item['bytes'])
        names.add(name)
    return record['files']

def verify_file(path: Path, identity: SourceIdentity) -> None:
    if path.is_symlink() or not path.is_file() or path.stat().st_size != identity.bytes:
        raise ValueError('Dependency size or type differs: ' + str(path))
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''): value.update(block)
    if value.hexdigest() != identity.sha256:
        raise ValueError('Dependency checksum differs: ' + str(path))

def bootstrap(lock: Path, cache: Path) -> list[Path]:
    dependencies = read_lock(lock)
    if cache.is_symlink(): raise ValueError('Cache cannot be a symlink')
    cache.mkdir(parents=True, exist_ok=True)
    if any(p.name not in {d['name'] for d in dependencies} for p in cache.iterdir()):
        raise ValueError('Unexpected dependency cache file')
    context = ssl.create_default_context()
    if Path('/etc/ssl/cert.pem').is_file(): context.load_verify_locations('/etc/ssl/cert.pem')
    result: list[Path] = []
    for dependency in dependencies:
        path = cache / dependency['name']
        identity = SourceIdentity(dependency['sha256'], dependency['bytes'])
        if not path.exists() and not path.is_symlink():
            with urllib.request.urlopen(dependency['url'], timeout=60, context=context) as response:
                if urlsplit(response.url).scheme != 'https': raise ValueError('Redirect left HTTPS')
                checked_copy(response, path, identity)
        verify_file(path, identity)
        result.append(path)
    return result

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock', type=Path, required=True)
    parser.add_argument('--cache', type=Path, required=True)
    args = parser.parse_args()
    paths = bootstrap(args.lock, args.cache)
    print(json.dumps({'status':'PASS','libraries':len(paths),'bytes':sum(p.stat().st_size for p in paths)}))
if __name__ == '__main__': main()
