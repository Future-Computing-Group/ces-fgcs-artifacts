from __future__ import annotations
import hashlib,json
from pathlib import Path
import pytest
from artifact_tools import submission_launcher as launcher

def setup_package(root:Path)->None:
    (root/'data.csv').write_bytes(b'id,time\n1,2.5\n')
    identity={'bytes':(root/'data.csv').stat().st_size,'sha256':hashlib.sha256((root/'data.csv').read_bytes()).hexdigest()}
    (root/'submission-manifest.json').write_text(json.dumps({'schema':'ces-fgcs-submission/v1','files':{'data.csv':identity}}))
    (root/'submission-seal.json').write_text(json.dumps({'manifestSha256':hashlib.sha256((root/'submission-manifest.json').read_bytes()).hexdigest()}))

def test_complete_package_verifies(tmp_path:Path,monkeypatch):
    setup_package(tmp_path);monkeypatch.setattr(launcher,'ROOT',tmp_path)
    assert launcher.verify()['status']=='PASS'

def test_changed_data_rejected(tmp_path:Path,monkeypatch):
    setup_package(tmp_path);monkeypatch.setattr(launcher,'ROOT',tmp_path)
    (tmp_path/'data.csv').write_bytes(b'id,time\n1,9.9\n')
    with pytest.raises(ValueError):launcher.verify()

def test_extra_files_rejected(tmp_path:Path,monkeypatch):
    setup_package(tmp_path);monkeypatch.setattr(launcher,'ROOT',tmp_path)
    (tmp_path/'extra.txt').write_text('unexpected')
    with pytest.raises(ValueError):launcher.verify()

def test_unsealed_manifest_rejected(tmp_path:Path,monkeypatch):
    setup_package(tmp_path);monkeypatch.setattr(launcher,'ROOT',tmp_path)
    (tmp_path/'submission-manifest.json').write_text('{}')
    with pytest.raises(ValueError):launcher.verify()

def test_external_link_rejected(tmp_path:Path,monkeypatch):
    setup_package(tmp_path);monkeypatch.setattr(launcher,'ROOT',tmp_path)
    (tmp_path/'data.csv').unlink();(tmp_path/'data.csv').symlink_to(tmp_path/'submission-seal.json')
    with pytest.raises(ValueError):launcher.verify()
