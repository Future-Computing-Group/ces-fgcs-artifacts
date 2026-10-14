"""Single entry point for the private CES FGCS submission candidate."""
from __future__ import annotations
import argparse,hashlib,json,subprocess,sys
from pathlib import Path,PurePosixPath
from typing import Any
ROOT=Path(__file__).resolve().parent

def digest(path:Path)->str:
    value=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1048576),b''):value.update(block)
    return value.hexdigest()

def verify()->dict[str,Any]:
    manifest=ROOT/'submission-manifest.json';seal=json.loads((ROOT/'submission-seal.json').read_text())
    if digest(manifest)!=seal['manifestSha256']:raise ValueError('Submission inventory differs from seal')
    record=json.loads(manifest.read_text())
    if record.get('schema')!='ces-fgcs-submission/v1' or not record.get('files'):raise ValueError('Invalid submission inventory')
    expected=set(record['files'])|{'submission-manifest.json','submission-seal.json'}
    paths=list(ROOT.rglob('*'))
    if any(p.is_symlink() for p in paths):raise ValueError('Submission package cannot contain links')
    actual={p.relative_to(ROOT).as_posix() for p in paths if p.is_file()}
    if expected!=actual:raise ValueError('Submission file inventory differs')
    for name,identity in record['files'].items():
        relative=PurePosixPath(name)
        if relative.is_absolute() or '..' in relative.parts or str(relative)!=name or '\\' in name:raise ValueError('Unsafe submission path')
        path=ROOT/name
        if path.stat().st_size!=identity['bytes'] or digest(path)!=identity['sha256']:raise ValueError('Changed submission file: '+name)
    return {'status':'PASS','files':len(actual),'manifestSha256':seal['manifestSha256'],'scope':'Private candidate file integrity; not public availability or redistribution clearance'}

def main()->None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('verify','all','results','figures','paper','replay-rq2','runtime-verify','runtime-stage','replay-rq1','replay-rq3-native','replay-rq3-comparison','build-source'))
    parser.add_argument('--work-dir',type=Path);parser.add_argument('--evidence-dir',type=Path)
    parser.add_argument('--target',choices=('native','docker','kubernetes','slurm'),default='native')
    parser.add_argument('--component',choices=('rq1','rc25','rq3','eisim','pureedgesim'))
    parser.add_argument('--javac',default='javac')
    parser.add_argument('--cell')
    parser.add_argument('--java',default='java');parser.add_argument('--paper',action='store_true');parser.add_argument('--replay-rq2',action='store_true')
    args=parser.parse_args();print(json.dumps(verify()),flush=True)
    if args.command=='verify':return
    if args.command=='runtime-verify':
        from artifact_tools.runtime_inventory import verify_runtimes
        print(json.dumps(verify_runtimes(ROOT/'runtimes',ROOT/'runtime-manifest.json'),indent=2));return
    if args.work_dir is None or args.work_dir.resolve().is_relative_to(ROOT) or ROOT.is_relative_to(args.work_dir.resolve()):parser.error('Choose --work-dir outside the package')
    if args.command=='build-source':
        if args.component is None:parser.error('build-source requires --component')
        subprocess.run([sys.executable,'-B','-m','artifact_tools.source_build','--package',str(ROOT),'--work-dir',str(args.work_dir.resolve()),'--component',args.component,'--javac',args.javac],cwd=ROOT,check=True);return
    if args.command=='runtime-stage':
        from artifact_tools.runtime_stage import stage_runtimes, stage_paper
        minimal=json.loads((ROOT/'runtime-manifest.json').read_text()).get('profile')=='paper-minimal-native'
        result=stage_paper(ROOT,args.work_dir) if minimal else stage_runtimes(ROOT/'runtimes',ROOT/'runtime-manifest.json',args.work_dir)
        print(json.dumps(result,indent=2));return
    if args.command=='replay-rq1':
        command=[sys.executable,'-B','-m','artifact_tools.replay_rq1','--root',str(args.work_dir.resolve())]
        if (ROOT/'dependencies.lock.json').exists():command+=['--java',args.java,'--lib-dir',str(args.work_dir.resolve()/'lib')]
        subprocess.run(command,cwd=ROOT,check=True);return
    if args.command.startswith('replay-rq3-'):
        command=[sys.executable,'-B','-m','artifact_tools.paper_replay','--root',str(args.work_dir.resolve()),'--java',args.java,'--mode',args.command.removeprefix('replay-rq3-')]
        if args.cell:command+=['--cell',args.cell]
        subprocess.run(command,cwd=ROOT,check=True);return
    command=[sys.executable,'-B',str(ROOT/'bundle/reproduce.py'),args.command,'--work-dir',str(args.work_dir.resolve()),'--java',args.java,'--target',args.target]
    if args.evidence_dir:command+=['--evidence-dir',str(args.evidence_dir.resolve())]
    if args.paper:command+=['--paper']
    if args.replay_rq2:command+=['--replay-rq2']
    subprocess.run(command,cwd=ROOT,check=True)

if __name__=='__main__':
    try:main()
    except (ValueError,OSError,subprocess.CalledProcessError) as exc:
        print('ERROR: '+str(exc),file=sys.stderr);raise SystemExit(1)
