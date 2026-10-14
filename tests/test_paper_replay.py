from __future__ import annotations
import json
from pathlib import Path
import pytest
from artifact_tools.paper_replay import native_comparison_command

def test_transport_changes_only_paths(tmp_path: Path):
    config=tmp_path/'config.json'
    scientific={'duration':60,'seed':12,'network':{'latency':0.1},'paths':{'outputFolder':'/rq3c/output','modelFolder':'/rq3c/models'}}
    config.write_text(json.dumps(scientific))
    command=['apptainer','exec','--bind','x:/rq3c','historical.sif','java','-Xmx16g','-Drq3c.seed=12','-cp','/rq3c/classes:/app/ces.jar:/app/lib/*','Main','--config','/rq3c/config.json']
    actual=native_comparison_command(command,tmp_path,tmp_path/'lib',tmp_path/'ces.jar','/java')
    assert actual[:3]==['/java','-Xmx16g','-Drq3c.seed=12']
    modified=json.loads(config.read_text()); assert {k:v for k,v in modified.items() if k!='paths'}=={k:v for k,v in scientific.items() if k!='paths'}
    assert modified['paths']['outputFolder']==str(tmp_path/'output')
    assert '/app/' not in ' '.join(actual)

def test_unexpected_command_rejected(tmp_path: Path):
    with pytest.raises(ValueError): native_comparison_command(['sh','-c','java'],tmp_path,tmp_path,tmp_path,'java')

def test_external_config_rejected(tmp_path: Path):
    with pytest.raises(ValueError):native_comparison_command(['apptainer','exec','image','java','--config','/other/config.json'],tmp_path,tmp_path,tmp_path,'java')


def test_container_path_mapping_preserves_science(tmp_path:Path):
    from artifact_tools.container_java import mapped_config
    original={'simulation':{'seed':4,'duration':60},'paths':{'outputFolder':'original','modelFolder':'model'},'taskTrace':{'tasks':[1,2]}}
    config=tmp_path/'case/config.json';config.parent.mkdir();config.write_text(json.dumps(original))
    mapped=mapped_config(config,tmp_path,Path('/work/case'))
    assert mapped['simulation']==original['simulation']
    assert mapped['taskTrace']==original['taskTrace']
    assert mapped['paths']['outputFolder']=='/work/case/evidence'
    with pytest.raises(ValueError):mapped_config(config,tmp_path/'other',Path('/work/case'))


def test_unknown_seed_block_stops_before_execution(tmp_path:Path):
    from artifact_tools.paper_replay import comparison_matrix
    (tmp_path/'replay-inputs/comparison-inputs').mkdir(parents=True)
    with pytest.raises(ValueError,match='Unknown frozen'):
        comparison_matrix(tmp_path,tmp_path/'work',tmp_path/'out','java',{},'../invalid')
    assert not (tmp_path/'work').exists()


def test_failed_replay_archived_before_scratch_cleanup(tmp_path:Path):
    from artifact_tools.paper_replay import replay_workspace
    from artifact_tools.runtime_archive import verify_archive
    with pytest.raises(ValueError,match='scientific mismatch'):
        with replay_workspace(tmp_path) as work:
            (work/'tasks.csv').write_bytes(b'id,time\n1,2\n')
            raise ValueError('scientific mismatch')
    assert not work.exists()
    assert verify_archive(tmp_path/'failed-evidence.tar.gz')['tasks.csv']['bytes']==12


def test_failed_archive_preserves_raw_scratch(tmp_path:Path,monkeypatch):
    from artifact_tools.paper_replay import replay_workspace
    def fail(*args):raise OSError('no space')
    monkeypatch.setattr('artifact_tools.runtime_archive.pack_directory',fail)
    with pytest.raises(OSError,match='no space'):
        with replay_workspace(tmp_path) as work:
            (work/'tasks.csv').write_bytes(b'evidence')
            raise ValueError('scientific mismatch')
    assert (work/'tasks.csv').read_bytes()==b'evidence'
    import shutil
    shutil.rmtree(work)


def test_container_adapter_does_not_modify_package_cache(tmp_path:Path):
    import shutil,subprocess,os
    from artifact_tools import container_java
    package=tmp_path/'package';tools=package/'artifact_tools';tools.mkdir(parents=True)
    shutil.copyfile(container_java.__file__,tools/'container_java.py')
    from artifact_tools import runtime_replay
    shutil.copyfile(runtime_replay.__file__,tools/'runtime_replay.py')
    env={**os.environ,'CES_PAPER_TRANSPORT':'invalid','CES_PAPER_WORK':str(tmp_path)}
    result=subprocess.run(['python3',str(tools/'container_java.py')],env=env,capture_output=True)
    assert result.returncode!=0
    assert not list(package.rglob('*.pyc'))


def test_upload_retries_and_checks_before_publish(monkeypatch):
    import hashlib,subprocess
    from artifact_tools.container_java import upload_configuration
    calls=[]
    def run(command,**kwargs):
        calls.append(command)
        if command[5]=='tee' and sum(c[5]=='tee' for c in calls)<2:
            raise subprocess.CalledProcessError(1,command)
    monkeypatch.setattr('subprocess.run',run)
    monkeypatch.setattr('subprocess.check_output',lambda *a,**k:hashlib.sha256(b'config').hexdigest()+'  filename')
    monkeypatch.setattr('time.sleep',lambda _:None)
    upload_configuration('pod',Path('/work/case'),b'config')
    assert sum(c[5]=='tee' for c in calls)==2
    assert calls[-1][4]=='mv'


def test_upload_hash_mismatch_never_publishes(monkeypatch):
    from artifact_tools.container_java import upload_configuration
    calls=[]
    monkeypatch.setattr('subprocess.run',lambda command,**kwargs:calls.append(command))
    monkeypatch.setattr('subprocess.check_output',lambda *a,**k:'0'*64+'  filename')
    with pytest.raises(ValueError,match='checksum'):upload_configuration('pod',Path('/work/case'),b'config')
    assert not any('mv' in c for c in calls)


def test_native_scientific_counters_are_exact():
    from artifact_tools.paper_replay import validate_native_science
    validate_native_science({'GeneratedTasks':'12','EngineSeconds':'9.2'},{'GeneratedTasks':'12'})
    with pytest.raises(ValueError):validate_native_science({'GeneratedTasks':'13'},{'GeneratedTasks':'12'})
    with pytest.raises(ValueError):validate_native_science({'GeneratedTasks':'12'},{})
