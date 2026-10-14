from pathlib import Path
import io,tarfile
import pytest
from artifact_tools.source_build import extract_source
@pytest.mark.parametrize('name,kind',[('../outside','file'),('source.java','link'),('duplicate','duplicate')])
def test_source_preflight_is_atomic(tmp_path:Path,name:str,kind:str):
    archive=tmp_path/'source.tar.gz'
    with tarfile.open(archive,'w:gz') as stream:
        first=tarfile.TarInfo('valid.java');first.size=3;stream.addfile(first,io.BytesIO(b'abc'))
        bad=tarfile.TarInfo(name)
        if kind=='link':bad.type=tarfile.SYMTYPE;bad.linkname='/outside';stream.addfile(bad)
        else:
            bad.size=3;stream.addfile(bad,io.BytesIO(b'abc'))
            if kind=='duplicate':stream.addfile(bad,io.BytesIO(b'abc'))
    with pytest.raises(ValueError):extract_source(archive,tmp_path/'output')
    assert not (tmp_path/'output').exists()


def test_javac_argument_paths_with_spaces(tmp_path:Path):
    import json,shutil,subprocess
    compiler=shutil.which('javac')
    if compiler is None:pytest.skip('JDK not installed')
    source=tmp_path/'source with spaces';source.mkdir()
    java=source/'Hello.java';java.write_text('public class Hello {}')
    args=tmp_path/'sources.txt';args.write_text(json.dumps(str(java),ensure_ascii=False)+'\n')
    classes=tmp_path/'classes';classes.mkdir()
    subprocess.run([compiler,'--release','17','-d',str(classes),'@'+str(args)],check=True,capture_output=True)
    assert (classes/'Hello.class').is_file()
