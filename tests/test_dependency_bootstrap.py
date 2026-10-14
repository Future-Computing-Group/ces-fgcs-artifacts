from __future__ import annotations
import hashlib, io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from artifact_tools.dependency_bootstrap import bootstrap, read_lock
class Response(io.BytesIO):
    url = 'https://example.org/a.jar'
class DependencyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.root = Path(self.temp.name)
        self.lock = self.root/'lock.json'
        self.record = {'schema':'ces-paper-dependencies/v1','files':[{'name':'a.jar','url':Response.url,'bytes':3,'sha256':hashlib.sha256(b'abc').hexdigest()}]}; self.write()
    def tearDown(self): self.temp.cleanup()
    def write(self): self.lock.write_text(json.dumps(self.record))
    def test_download_and_reverify(self):
        with patch('urllib.request.urlopen',return_value=Response(b'abc')) as fetch:
            bootstrap(self.lock,self.root/'cache'); bootstrap(self.lock,self.root/'cache'); self.assertEqual(fetch.call_count,1)
        (self.root/'cache/a.jar').write_bytes(b'bad')
        with self.assertRaises(ValueError): bootstrap(self.lock,self.root/'cache')
    def test_bad_download(self):
        for data in (b'ab',b'abcd',b'bad'):
            with patch('urllib.request.urlopen',return_value=Response(data)):
                with self.assertRaises(ValueError): bootstrap(self.lock,self.root/'cache')
            self.assertEqual(list((self.root/'cache').iterdir()),[])
    def test_unsafe_lock(self):
        for name,url in [('../a.jar',Response.url),('a.jar','http://example.org/a.jar'),('a.jar','https://user:secret@example.org/a.jar')]:
            self.record['files'][0].update(name=name,url=url); self.write()
            with self.assertRaises(ValueError): bootstrap(self.lock,self.root/'cache')
            self.assertFalse((self.root/'cache').exists())
    def test_duplicate(self):
        self.record['files']*=2; self.write()
        with self.assertRaises(ValueError): read_lock(self.lock)
    def test_unexpected(self):
        (self.root/'cache').mkdir(); (self.root/'cache/extra.jar').write_bytes(b'abc')
        with self.assertRaises(ValueError): bootstrap(self.lock,self.root/'cache')
    def test_symlink(self):
        (self.root/'cache').mkdir(); (self.root/'a').write_bytes(b'abc'); (self.root/'cache/a.jar').symlink_to(self.root/'a')
        with self.assertRaises(ValueError): bootstrap(self.lock,self.root/'cache')
