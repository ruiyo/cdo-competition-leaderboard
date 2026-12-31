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

    def test_validation_opening(self):
        import json
        from unittest.mock import patch
        from portal import instant
        api=Fake('validation')
        api.add(1,'admin',1,ref=True)
        api.add(2,'entrant',2)
        original=api.discover
        def discover(*args):
            owner,phase,teams,items=original(*args)
            phase['start']='2020-01-02T00:00:00Z'
            return owner,phase,teams,items
        api.discover=discover
        for when,early in [('2020-01-01T23:59:59Z',True),('2020-01-02T00:00:00Z',False)]:
            with tempfile.TemporaryDirectory() as tmp,patch('cloud.datetime') as c,patch('sync.datetime') as s:
                c.now.return_value=s.now.return_value=instant(when)
                out=Path(tmp)/'site'
                build(api,{'validation':dict(competition_id=9,auto_internal=True)}, {},out)
                folder=out/'validation'
                page=(folder/'index.html').read_text()
                data=json.loads((folder/'leaderboard.json').read_text())
                self.assertNotIn('Internal Testing',page)
                self.assertEqual(data['upcoming'],early)
                if early:
                    self.assertIn('class="status">Upcoming',page)
                    self.assertEqual((data['rows'],data['progress'],data['pending_count']),([],[],0))
                    self.assertEqual(len((folder/'leaderboard.csv').read_text().splitlines()),1)
                else:
                    self.assertEqual([r['team_name'] for r in data['rows'] if r['rank']],['entrant'])
