"""Replay frozen RQ3 cases using installed Java and the minimal paper classpath."""
from __future__ import annotations
import argparse, importlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from typing import Any, Iterator
from contextlib import contextmanager
from artifact_tools.runtime_replay import digest, isolated_configuration
from artifact_tools.dependency_bootstrap import bootstrap

FIELDS = ('simulator','variant','devices','seed','generatedTasks','successfulTasks',
          'terminalTasks','rightCensoredTasks','successRate')


def native_comparison_command(command: list[str], root: Path, lib: Path, jar: Path,
                              java: str) -> list[str]:
    """Translate the frozen controller's container paths; keep JVM/model arguments."""
    if command[:2] != ['apptainer','exec'] or command.count('java') != 1:
        raise ValueError('Unexpected comparison command')
    def translated(argument: str) -> str:
        return argument.replace('/rq3c', str(root)).replace('/app/ces.jar', str(jar)).replace('/app/lib', str(lib))
    arguments = [translated(arg) for arg in command[command.index('java') + 1:]]
    if '--config' in arguments:
        config = Path(arguments[arguments.index('--config') + 1])
        if not config.resolve().is_relative_to(root.resolve()):
            raise ValueError('Generated comparison config is outside the case directory')
        value = json.loads(config.read_text())
        paths = value['paths']
        converted = isolated_configuration(value, Path(translated(paths['outputFolder'])),
                                           Path(translated(paths['modelFolder'])))
        config.write_text(json.dumps(converted, indent=2) + '\n')
    return [java, *arguments]


def validate_native_science(actual: dict[str, str], expected: dict[str, str]) -> None:
    if not expected: raise ValueError('Missing native scientific contract')
    for field, value in expected.items():
        if actual.get(field) != value:
            raise ValueError('Native scientific counter differs: ' + field)


def native_matrix(root: Path, work: Path, output: Path, java: str,
                  golden: dict[str, Any]) -> list[dict[str, Any]]:
    native = importlib.import_module('tools.run_rq3_confirmatory_campaign')
    control = root / 'rq3-control'
    plan = json.loads((control / 'plan.json').read_text())
    if len(plan['runs']) != 60 or digest(root/'rq3-scalability.jar') != plan['jarSha256']:
        raise ValueError('Native plan or application identity differs')
    receipts: list[dict[str, Any]] = []
    for case in plan['runs']:
        config = control / case['config']
        if digest(config) != case['configSha256']: raise ValueError('Native input changed')
        destination = work / case['runId']; destination.mkdir()
        resolved = destination/'config.json'
        resolved.write_text(json.dumps(isolated_configuration(json.loads(config.read_text()),
                            destination/'output', destination/'models')))
        command = [java,'-Xms1g','-Xmx8g','-XX:ActiveProcessorCount=8','-cp',
                   f"{root/'rq3-scalability.jar'}{os.pathsep}{root/'lib'}/*",
                   'fi.oulu.fcg.ces.Main','--config',str(resolved)]
        # Replay verifies scientific outputs; original timing/RSS evidence remains authoritative.
        with (output/(case['runId']+'.stdout.log')).open('x') as stdout, \
                (output/(case['runId']+'.stderr.log')).open('x') as stderr:
            subprocess.run(command, stdout=stdout, stderr=stderr, check=True, timeout=14400)
        validation = native.validate_outputs(destination/'output',case['devices'])
        validate_native_science(validation['scalability'], golden['nativeScience'][case['runId']])
        hashes = [value for name,value in validation['artifactSha256'].items() if name.endswith('_tasks.csv')]
        if hashes != [golden['native'][case['runId']]]: raise ValueError('Native task ledger differs')
        receipts.append({'runId':case['runId'],'status':'PASS',**validation})
        shutil.rmtree(destination)
        print('native',len(receipts),'of 60',flush=True)
    return receipts


def comparison_matrix(root: Path, work: Path, output: Path, java: str,
                      golden: dict[str, Any], selected_cell: str | None = None) -> list[dict[str, Any]]:
    sources = sorted((root/"replay-inputs/comparison-inputs").iterdir())
    if selected_cell is not None:
        sources = [source for source in sources if source.name == selected_cell]
        if len(sources) != 1: raise ValueError("Unknown frozen comparison cell")
    comparison = importlib.import_module('tools.rq3c.run_campaign')
    original = comparison.run_monitored
    receipts: list[dict[str, Any]] = []
    try:
        for source in sources:
            local = work/source.name; local.mkdir()
            for manifest in ('manifest-sha256.json','runtime-manifest-sha256.json'):
                for name,expected in json.loads((source/manifest).read_text()).items():
                    relative = Path(name)
                    if relative.is_absolute() or '..' in relative.parts: raise ValueError('Unsafe input path')
                    if digest(source/name) != expected: raise ValueError('Comparison input differs')
                    target = local/name; target.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(source/name,target)
            (local/'results').mkdir()
            def monitored(command: list[str], log: Path, environment: dict[str,str], timeout: int) -> Any:
                translated = native_comparison_command(command,local,root/'lib',root/'rc25-native/ces.jar',java)
                return original(translated,log,environment,timeout)
            comparison.run_monitored = monitored
            for case in json.loads((local/'plan.json').read_text())['cells']:
                name=f"d{case['devices']:05d}-s{case['seed']}-{case['simulator']}"
                # execute constructs a legacy command; the adapter executes only the installed JVM.
                receipt = comparison.execute(local,Path('native-transport-unused'),case,28800)
                for field in FIELDS:
                    if receipt[field] != golden['comparison'][name][field]:
                        raise ValueError('Comparison scientific result differs: '+name+'/'+field)
                destination = local/'results'/name
                if case['simulator'] == 'ces':
                    hashes=[digest(p) for p in (destination/'simulator-output').rglob('*_tasks.csv')]
                    if hashes != [golden['comparisonLedgers'][name]]: raise ValueError('CES comparison ledger differs')
                receipts.append({key:value for key,value in receipt.items() if key != 'command'})
                shutil.copyfile(destination/'stdout.log',output/(name+'.stdout.log'))
                shutil.rmtree(destination)
                print('comparison',len(receipts),'of 75',flush=True)
            shutil.rmtree(local)
    finally:
        comparison.run_monitored = original
    return receipts


@contextmanager
def replay_workspace(output: Path) -> Iterator[Path]:
    """Remove scratch only after success or a verified failure archive."""
    work = Path(tempfile.mkdtemp(prefix='ces-paper-replay-', dir=os.environ.get('TMPDIR')))
    try:
        yield work
    except BaseException:
        if any(p.is_file() for p in work.rglob('*')):
            from artifact_tools.runtime_archive import pack_directory
            pack_directory(work, output/'failed-evidence.tar.gz')
        shutil.rmtree(work)
        raise
    else:
        shutil.rmtree(work)


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--mode',choices=['native','comparison'],required=True)
    parser.add_argument('--java',default='java')
    parser.add_argument('--cell',help='Optional frozen comparison seed block for cluster jobs')
    args=parser.parse_args();root=args.root.resolve(strict=True)
    from artifact_tools.runtime_stage import verify_stage
    verify_stage(root)
    java=shutil.which(args.java)
    if java is None: raise ValueError('Installed Java is required')
    bootstrap(root/'dependencies.lock.json',root/'lib')
    sys.path.insert(0,str(root/'replay-inputs/source'))
    golden=json.loads((root/'paper-replay-goldens.json').read_text())
    if args.cell and args.mode != 'comparison': parser.error('--cell applies only to comparison')
    if args.cell and args.cell not in {name.rsplit('-', 1)[0] for name in golden['comparison']}:
        raise ValueError('Unknown frozen comparison cell')
    output=root/('rq3-'+args.mode+('-'+args.cell if args.cell else '')+'-minimal-replay');output.mkdir(exist_ok=False)
    with replay_workspace(output) as work:
        runner=native_matrix if args.mode=='native' else comparison_matrix
        receipts=runner(root,work,output,java,golden, args.cell) if args.mode == "comparison" else runner(root,work,output,java,golden)
    if len(receipts) != (60 if args.mode=='native' else (3 if args.cell else 75)): raise ValueError('Incomplete matrix')
    (output/'verification.json').write_text(json.dumps({'status':'PASS','freshCases':len(receipts),
        'transport':'installed Java; five locked external libraries','validationOnly':True,'cell':args.cell,
        'receipts':receipts},indent=2)+'\n')
if __name__ == '__main__': main()
