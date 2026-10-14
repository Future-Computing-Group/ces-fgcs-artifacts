import io
import json
import tarfile

import pytest

from artifact_tools.license_inventory import container_metadata, debian_records, safe_name


def tar_bytes(entries):
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w") as archive:
        for name, content in entries:
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    return output.getvalue()


def test_debian_continuations():
    assert debian_records("Package: foo\nDescription: first\n second\n\n") == [
        {"Package": "foo", "Description": "first\nsecond"}]


@pytest.mark.parametrize("text", [" duplicate", "X: a\nX: b", "broken"])
def test_invalid_debian_records(text):
    with pytest.raises(ValueError):
        debian_records(text)


@pytest.mark.parametrize("name", ["../x", "/x", "a/../b", "a\\b"])
def test_unsafe_paths(name):
    with pytest.raises(ValueError):
        safe_name(name)


def test_manifest_order_and_whiteouts(tmp_path):
    status = b"Package: foo\nVersion: 1\nStatus: install ok installed\n\n"
    base = tar_bytes([("var/lib/dpkg/status", status),
                      ("usr/share/doc/foo/copyright", b"old")])
    upper = tar_bytes([("usr/share/doc/foo/copyright", b"new"),
                       ("usr/share/doc/foo/.wh.copyright", b"")])
    manifest = json.dumps([{"Layers": ["base/layer.tar", "upper/layer.tar"]}]).encode()
    path = tmp_path / "image.tar"
    path.write_bytes(tar_bytes([("upper/layer.tar", upper),
                               ("base/layer.tar", base), ("manifest.json", manifest)]))
    result = container_metadata(path)
    assert result["notices"]["usr/share/doc/foo/copyright"] == "new"
    assert result["packages"][0]["copyrightPresent"]


def test_missing_database_fails(tmp_path):
    path = tmp_path / "image.tar"
    path.write_bytes(tar_bytes([("manifest.json", b'[{"Layers": []}]')]))
    with pytest.raises(ValueError, match="database"):
        container_metadata(path)


def test_directory_notice_link(tmp_path):
    layer = io.BytesIO()
    with tarfile.open(fileobj=layer, mode='w') as archive:
        status = b'Package: foo\nVersion: 1\nStatus: install ok installed\n'
        for name, content in [('var/lib/dpkg/status', status),
                              ('usr/share/doc/base/copyright', b'license')]:
            entry = tarfile.TarInfo(name)
            entry.size = len(content)
            archive.addfile(entry, io.BytesIO(content))
        link = tarfile.TarInfo('usr/share/doc/foo')
        link.type = tarfile.SYMTYPE
        link.linkname = 'base'
        archive.addfile(link)
    path = tmp_path / 'image.tar'
    path.write_bytes(tar_bytes([('manifest.json', b'[{"Layers": ["a/layer.tar"]}]'),
                               ('a/layer.tar', layer.getvalue())]))
    result = container_metadata(path)
    assert result['notices']['usr/share/doc/foo/copyright'] == 'license'
