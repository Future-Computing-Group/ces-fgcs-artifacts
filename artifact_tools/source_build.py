"""Build frozen research sources with API-only dependencies and explicit javac flags."""
from __future__ import annotations
import argparse, json, shutil, subprocess, tarfile, tempfile
from pathlib import Path
from artifact_tools.candidate import safe_relative, sha256
from artifact_tools.dependency_bootstrap import bootstrap

ARCHIVES = {'rq1':'rq1-calibrated-java-source.tar.gz','rc25':'rc25-java-source.tar.gz',
            'rq3':'rq3-scalability-java-source.tar.gz','eisim':'eisim-baseline-source.tar.gz',
            'pureedgesim':'pureedgesim-baseline-source.tar.gz'}


def extract_source(archive: Path, destination: Path) -> None:
    """Validate the entire source archive before extracting regular files."""
    with tarfile.open(archive,'r:gz') as stream:
        members=stream.getmembers();seen:set[str]=set()
        for member in members:
            name=member.name.rstrip('/') if member.isdir() else member.name
            safe_relative(name)
            if name in seen or not (member.isfile() or member.isdir()):
                raise ValueError('Unsafe or duplicate source member')
            seen.add(name)
        destination.mkdir(exist_ok=False)
        for member in members:
            if not member.isfile():continue
            target=destination/safe_relative(member.name);target.parent.mkdir(parents=True,exist_ok=True)
            source=stream.extractfile(member)
            if source is None:raise ValueError('Unreadable source member')
            with source,target.open('xb') as output:shutil.copyfileobj(source,output)


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path,required=True)
    parser.add_argument('--component',choices=ARCHIVES,required=True)
    parser.add_argument('--javac',default='javac')
    args=parser.parse_args();package=args.package.resolve(strict=True);work=args.work_dir.resolve()
    if work.is_relative_to(package) or work.exists():raise ValueError('Choose a fresh external build directory')
    compiler=shutil.which(args.javac)
    if compiler is None:raise ValueError('JDK javac is required')
    from artifact_tools import submission_launcher
    submission_launcher.ROOT=package;submission_launcher.verify()
    work.mkdir(parents=True)
    lib=work/'build-libraries';bootstrap(package/'build-dependencies.lock.json',lib)
    extract_source(package/'sources'/ARCHIVES[args.component],work/'source')
    candidates=list((work/'source').rglob('src/main/java'))
    source=candidates[0] if candidates else work/'source/src'
    if len(candidates)>1 or not source.is_dir():raise ValueError('Ambiguous source tree')
    files=sorted(source.rglob('*.java'))
    if not files:raise ValueError('Source archive contains no Java files')
    classes=work/'classes';classes.mkdir()
    adapters=[p for p in files if args.component=='eisim' and p.stem in ('Rq3cMain','Rq3cPoissonTaskGenerator')]
    base=[p for p in files if p not in adapters]
    # The baseline capture includes exactly the source files used in its frozen class tree.
    argfile=work/'base-sources.txt';argfile.write_text('\n'.join(json.dumps(str(p), ensure_ascii=False) for p in base)+'\n')
    flags=['--release','17']
    if args.component!='pureedgesim':flags+=['-g']
    if args.component in ('rq1','rc25','rq3'):flags+=['-Xpkginfo:always','-encoding','UTF-8']
    commands=[[compiler,*flags,'-cp',str(lib)+'/*','-d',str(classes),'@'+str(argfile)]]
    if adapters:commands.append([compiler,'--release','17','-cp',str(classes)+':'+str(lib)+'/*','-d',str(classes),*[str(p) for p in adapters]])
    with (work/'compiler.log').open('x') as log:
        for command in commands:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True)
    inventory={p.relative_to(classes).as_posix():sha256(p) for p in classes.rglob('*.class')}
    (work/'build-verification.json').write_text(json.dumps({'status':'COMPILED','component':args.component,
        'sourceArchiveSha256':sha256(package/'sources'/ARCHIVES[args.component]),
        'buildLockSha256':sha256(package/'build-dependencies.lock.json'),'classes':inventory,
        'scope':'Source compilation; scientific replay equality requires separate replay checks'},indent=2)+'\n')
    print(json.dumps({'status':'COMPILED','component':args.component,'classes':len(inventory)}))
if __name__=='__main__':main()
