"""Publication integrity, safe extraction and scientific comparison tests."""
from __future__ import annotations
import io
import json
from pathlib import Path
import tarfile
import pytest
from artifact_tools.candidate import compare_claims, safe_extract, safe_relative, sha256, verify_bundle, work_root
from artifact_tools.candidate import verify_runtime
from artifact_tools.candidate import verify_evidence_bootstrap

def bundle(root: Path) -> None:
    root.mkdir()
    (root / 'data.txt').write_text('frozen')
    manifest = {'schema': 'ces-publication-candidate/v1', 'files': {
        'data.txt': {'bytes': 6, 'sha256': sha256(root / 'data.txt')}}}
    (root / 'manifest.json').write_text(json.dumps(manifest))
    (root / 'seal.json').write_text(json.dumps({'manifestSha256': sha256(root / 'manifest.json')}))

@pytest.mark.parametrize('name', ['../escape', '/absolute', 'a/../b', 'a//b', 'a\\b', 'C:drive', ''])
def test_unsafe_paths_rejected(name: str) -> None:
    with pytest.raises(ValueError): safe_relative(name)

def test_inventory_rejects_changed_missing_and_extra_files(tmp_path: Path) -> None:
    root = tmp_path / 'bundle'; bundle(root)
    assert verify_bundle(root)['status'] == 'PASS'
    (root / 'extra').write_text('not sealed')
    with pytest.raises(ValueError, match='inventory'): verify_bundle(root)
    (root / 'extra').unlink(); (root / 'data.txt').write_text('edited')
    with pytest.raises(ValueError, match='changed'): verify_bundle(root)
    (root / 'data.txt').unlink()
    with pytest.raises(ValueError, match='inventory'): verify_bundle(root)

def test_changed_manifest_and_symlinks_rejected(tmp_path: Path) -> None:
    root = tmp_path / 'bundle'; bundle(root)
    saved = (root / 'manifest.json').read_bytes(); (root / 'manifest.json').write_text('{}')
    with pytest.raises(ValueError, match='seal'): verify_bundle(root)
    (root / 'manifest.json').write_bytes(saved); (root / 'link').symlink_to(root / 'data.txt')
    with pytest.raises(ValueError, match='symlink'): verify_bundle(root)

def make_tar(path: Path, names: list[str], link: bool = False) -> None:
    with tarfile.open(path, 'w:gz') as archive:
        for name in names:
            item = tarfile.TarInfo(name)
            if link:
                item.type = tarfile.SYMTYPE; item.linkname = '/tmp/escape'; archive.addfile(item)
            else:
                item.size = 3; archive.addfile(item, io.BytesIO(b'abc'))

@pytest.mark.parametrize('names,link', [(['expected/a', '../escape'], False),
    (['wrong/a'], False), (['expected/a', 'expected/a'], False), (['expected/a'], True)])
def test_full_tar_validated_before_writing(tmp_path: Path, names: list[str], link: bool) -> None:
    archive, output = tmp_path / 'input.tar.gz', tmp_path / 'output'; make_tar(archive, names, link)
    with pytest.raises(ValueError): safe_extract(archive, output, 'expected')
    assert not output.exists()

def test_safe_extraction_and_existing_destination_rejection(tmp_path: Path) -> None:
    archive, output = tmp_path / 'input.tar.gz', tmp_path / 'output'; make_tar(archive, ['expected/a', 'expected/b'])
    safe_extract(archive, output, 'expected'); assert (output / 'expected/a').read_bytes() == b'abc'
    with pytest.raises(FileExistsError): safe_extract(archive, output, 'expected')

def test_work_directory_cannot_modify_sealed_bundle(tmp_path: Path) -> None:
    root = tmp_path / 'bundle'; root.mkdir()
    for invalid in [root, root / 'results', tmp_path]:
        with pytest.raises(ValueError): work_root(root, invalid)
    assert work_root(root, tmp_path / 'work').is_dir()

def test_endpoint_order_independent_but_values_and_duplicates_rejected() -> None:
    rows = [{'campaign':'timing','domain':'pouta','endpoint':'q50','covered':60},
            {'campaign':'timing','domain':'pouta','endpoint':'q90','covered':57}]
    compare_claims({'rq1':rows}, {'rq1':list(reversed(rows))})
    with pytest.raises(ValueError, match='claims differ'):
        compare_claims({'rq1':rows}, {'rq1':[dict(rows[0]), {**rows[1], 'covered':60}]})
    with pytest.raises(ValueError, match='Duplicate'):
        compare_claims({'rq1':rows}, {'rq1':[rows[0], rows[0]]})

def test_replay_rejects_extra_jars_and_changed_runtime(tmp_path: Path) -> None:
    runtime = tmp_path / 'runtime'; runtime.mkdir()
    jar = runtime / 'ces.jar'; jar.write_bytes(b'original')
    inventory = {'ces.jar':sha256(jar)}; verify_runtime(runtime, inventory)
    extra = runtime / 'injected.jar'; extra.write_bytes(b'extra')
    with pytest.raises(ValueError, match='inventory'): verify_runtime(runtime, inventory)
    extra.unlink(); jar.write_bytes(b'modified')
    with pytest.raises(ValueError, match='changed'): verify_runtime(runtime, inventory)

def test_cached_verifier_is_bound_before_execution(tmp_path: Path) -> None:
    evidence = tmp_path / 'evidence'; (evidence / 'scripts').mkdir(parents=True)
    verifier = evidence / 'scripts/verify_package.py'; verifier.write_text('original')
    manifest = evidence / 'manifest.json'; manifest.write_text(json.dumps({'files':{
        'scripts/verify_package.py':sha256(verifier)}}))
    expected = sha256(manifest); verify_evidence_bootstrap(evidence, expected)
    verifier.write_text('changed')
    with pytest.raises(ValueError, match='bootstrap'): verify_evidence_bootstrap(evidence, expected)
    manifest.write_text('{}')
    with pytest.raises(ValueError, match='identity'): verify_evidence_bootstrap(evidence, expected)
