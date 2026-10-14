#!/usr/bin/env python3
"""Java executable adapter for private Docker or an existing Kubernetes worker."""
from __future__ import annotations
import hashlib,json,os,re,subprocess,sys,time,uuid
from pathlib import Path
from typing import Any
sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from artifact_tools.runtime_replay import isolated_configuration

def mapped_config(config: Path, root: Path, remote: Path) -> dict[str, Any]:
    if not config.resolve().is_relative_to(root.resolve()):raise ValueError('Configuration outside replay work')
    return isolated_configuration(json.loads(config.read_text()),remote/'evidence',remote/'models')

def upload_configuration(pod: str, remote: Path, encoded: bytes) -> None:
    """Retry only idempotent uploads; verify bytes before publishing the config."""
    expected = hashlib.sha256(encoded).hexdigest()
    for attempt in range(3):
        temporary = remote / ('config-upload-' + uuid.uuid4().hex + '.json')
        try:
            subprocess.run(['oc','exec','-i',pod,'--','tee',str(temporary)],
                           input=encoded, stdout=subprocess.DEVNULL, check=True)
            actual = subprocess.check_output(['oc','exec',pod,'--','sha256sum',str(temporary)],text=True).split()[0]
            if actual != expected: raise ValueError('Uploaded configuration checksum differs')
            subprocess.run(['oc','exec',pod,'--','mv',str(temporary),str(remote/'config.json')],check=True)
            return
        except subprocess.CalledProcessError:
            if attempt == 2: raise
            time.sleep(1)


def main() -> None:
    arguments=sys.argv[1:];mode=os.environ['CES_PAPER_TRANSPORT'];work=Path(os.environ['CES_PAPER_WORK']).resolve(strict=True)
    if mode=='docker':
        image=os.environ['CES_PAPER_IMAGE']
        if not image or image.startswith('-'):raise ValueError('Invalid container image')
        subprocess.run(['docker','run','--rm','--platform','linux/amd64','--network','none','--cpus','1','--memory','2g',
                        '--mount',f'type=bind,src={work},dst={work}',image,*arguments],check=True)
    elif mode=='kubernetes':
        pod=os.environ['CES_PAPER_POD']
        if not re.fullmatch('[a-z0-9][a-z0-9.-]*',pod):raise ValueError('Invalid worker pod')
        if arguments==['-version']:
            subprocess.run(['oc','exec',pod,'--','java','-version'],check=True);return
        if arguments.count('--config')!=1 or arguments.count('-cp')!=1:raise ValueError('Unexpected Java command')
        index=arguments.index('--config')+1;config=Path(arguments[index]);case=config.parent.name
        if not re.fullmatch('[a-z0-9-]+',case):raise ValueError('Invalid case name')
        base=Path(os.environ.get('CES_PAPER_POD_WORK','/work'))
        if not base.is_absolute() or '..' in base.parts:raise ValueError('Invalid worker directory')
        remote=base/('run-'+hashlib.sha256(str(work).encode()).hexdigest()[:16])/case
        value=mapped_config(config,work,remote)
        subprocess.run(['oc','exec',pod,'--','mkdir','-p',str(remote)],check=True)
        encoded=json.dumps(value).encode()
        upload_configuration(pod,remote,encoded)
        with (config.parent/'transport.json').open('x') as record:
            json.dump({'transport':'kubernetes','requestedConfigSha256':hashlib.sha256(config.read_bytes()).hexdigest(),
                       'executedConfigSha256':hashlib.sha256(encoded).hexdigest(),
                       'pathsChanged':['outputFolder','modelFolder'],'classPath':'/app/ces.jar:/app/lib/*'},record)
        arguments[index]=str(remote/'config.json');arguments[arguments.index('-cp')+1]='/app/ces.jar:/app/lib/*'
        subprocess.run(['oc','exec',pod,'--','java',*arguments],check=True)
        destination=Path(json.loads(config.read_text())['paths']['outputFolder'])
        if destination.exists():raise FileExistsError(destination)
        subprocess.run(['oc','cp',f'{pod}:{remote}/evidence',str(destination)],check=True)
    else:raise ValueError('Unknown container transport')
if __name__=='__main__':main()
