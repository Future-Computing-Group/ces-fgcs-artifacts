from __future__ import annotations
import hashlib,io,json,tarfile
from pathlib import Path
import pytest
from artifact_tools.submission_export import transform,finalize_metadata,export_archive
from artifact_tools.runtime_archive import verify_archive

def test_json_numbers_and_author_attribution_preserved():
    source={'latency':1.234,'tasks':24000,'seed':20261006,'covered':True,'path':'/Users/namdo/Desktop/research/future-computing-group/eisim-revision/run','author':'Nam Do','copyright':'Henna Kokkonen'}
    result=json.loads(transform(json.dumps(source).encode(),'receipt.json'))
    assert result=={**source,'path':'./workspace/research-workspace/run'}

def test_csv_bytes_never_normalized():
    data=b'id,latency\r\n1,0.0001000\r\n'
    assert transform(data,'tasks.csv')==data
    with pytest.raises(ValueError):transform(b'path\n/Users/namdo/results\n','tasks.csv')

def test_credentials_fail_closed():
    with pytest.raises(ValueError):transform(b'-----BEGIN PRIVATE KEY-----','private.txt')

def test_changed_hash_references_follow_receipt_chain():
    original=b'{"path":"/Users/namdo/output","latency":2.5}'
    first=json.dumps({'artifactHashes':{'a.json':hashlib.sha256(original).hexdigest()}}).encode()
    second=json.dumps({'sha256':hashlib.sha256(first).hexdigest()}).encode()
    records={'a.json':(original,transform(original,'a.json')),'first.json':(first,first),'second.json':(second,second)}
    result=finalize_metadata(records)
    assert json.loads(result['first.json'])['artifactHashes']['a.json']==hashlib.sha256(result['a.json']).hexdigest()
    assert json.loads(result['second.json'])['sha256']==hashlib.sha256(result['first.json']).hexdigest()

def test_archive_headers_and_inventory_are_clean(tmp_path:Path):
    source=tmp_path/'source.tar.gz'
    with tarfile.open(source,'w:gz') as stream:
        for name,data in [('receipt.json',b'{"root":"/home/vdo/data","successRate":0.75}'),('tasks.csv',b'id,time\n1,2.50\n'),('._metadata',b'private sidecar')]:
            info=tarfile.TarInfo(name);info.size=len(data);info.uid=502;info.uname='private-user';info.mtime=12345;stream.addfile(info,io.BytesIO(data))
    destination=tmp_path/'export.tar.gz'
    record=export_archive(source,destination,expected_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    assert record['files']==2 and record['byteIdenticalCsvFiles']==1
    assert verify_archive(destination)['tasks.csv']['sha256']==hashlib.sha256(b'id,time\n1,2.50\n').hexdigest()
    with tarfile.open(destination) as stream:
        assert all(m.uid==0 and m.gid==0 and m.uname=='' and m.mtime==0 for m in stream)
    with pytest.raises(FileExistsError):export_archive(source,destination,expected_sha256=hashlib.sha256(source.read_bytes()).hexdigest())

def test_unverified_input_never_creates_output(tmp_path:Path):
    source=tmp_path/'source.tar.gz';source.write_bytes(b'not a valid archive')
    output=tmp_path/'out.tar.gz'
    with pytest.raises(ValueError):export_archive(source,output,expected_sha256='0'*64)
    assert not output.exists()

def test_metadata_key_collisions_are_rejected():
    with pytest.raises(ValueError):transform(b'{"/home/vdo":1,"/home/ubuntu":2}','receipt.json')

def test_external_archive_digest_reference_is_updated():
    source=b'{"archiveSha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}'
    result=finalize_metadata({'receipt.json':(source,source)},{'a'*64:'b'*64})
    assert json.loads(result['receipt.json'])['archiveSha256']=='b'*64

def test_gzip_configuration_tracks_encoded_and_decoded_hashes(tmp_path:Path):
    import gzip
    decoded=b'{"paths":{"outputDirectory":"/Users/namdo/results"},"seed":42}'
    compressed=gzip.compress(decoded,mtime=0)
    protocol=json.dumps({'configSha256':hashlib.sha256(decoded).hexdigest(),'archiveSha256':hashlib.sha256(compressed).hexdigest()}).encode()
    source=tmp_path/'in.tar.gz'
    with tarfile.open(source,'w:gz') as t:
        for name,data in [('config.json.gz',compressed),('protocol.json',protocol)]:
            info=tarfile.TarInfo(name);info.size=len(data);t.addfile(info,io.BytesIO(data))
    target=tmp_path/'out.tar.gz';export_archive(source,target,expected_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    with tarfile.open(target) as t:
        output=t.extractfile('config.json.gz').read();record=json.load(t.extractfile('protocol.json'))
    assert record['configSha256']==hashlib.sha256(gzip.decompress(output)).hexdigest()
    assert record['archiveSha256']==hashlib.sha256(output).hexdigest()
    assert json.loads(gzip.decompress(output))['seed']==42
