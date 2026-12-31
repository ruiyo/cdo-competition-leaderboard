import unittest,tempfile
from pathlib import Path
from test_sync import Fake
from cloud import build
class PagesTest(unittest.TestCase):
    def test_sanitized(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'public'
            api=Fake('validation')
            api.add(1,'Demo',3)
            build(api,{'validation':{'competition_id':9}}, {},out)
            self.assertEqual(len(list(out.rglob('index.html'))),8)
            for p in out.rglob('*.*'):
                if p.suffix in ('.zip','.pdf','.webp'):continue
                for key in ['source_tree_sha256','seed_results','secret@','submission_id','task_id']:
                    self.assertNotIn(key,p.read_text())
    def test_bad_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'public'
            api=Fake('validation'); api.add(1,'Demo',3);api.broken=True
            with self.assertRaises(ValueError):build(api,{'validation':{'competition_id':9}}, {},out)
            self.assertFalse(out.exists())
