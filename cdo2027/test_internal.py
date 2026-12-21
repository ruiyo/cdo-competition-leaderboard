import os, tempfile, unittest
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
from cloud import internal_window
from test_sync import Fake
from sync import BASELINES,snapshot
from design import render

class Internal(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.api=Fake('validation')
        self.api.add(1,'admin',1,ref=True)
        self.second=self.api.add(2,'admin',2,invalid=True)
        for i in range(201,229):
            self.api.values[i]['source_tree_sha256']=list(BASELINES)[1]

    def read(self,internal=True,final=False):
        return snapshot(self.api,'validation',dict(competition_id=9,internal=internal),{},self.root,final=final)

    def test_two_algorithms(self):
        data=self.read()
        self.assertEqual([(r['team_name'],r['total_points']) for r in data['rows']],[('CCSA-DES',55),('MASOIE',27)])
        self.assertEqual(data['rows'][1]['functions']['F1']['points'],0)
        self.assertTrue('Internal Testing' in render(data,False,['validation']))
        for data in [self.read(False),self.read(final=True)]:
            self.assertFalse(data['internal'])
            self.assertTrue(all(r['rank'] is None and r['is_baseline'] for r in data['rows']))

    def test_partial(self):
        self.second['status']=self.api.rows[-1]['status']='Running'
        data=self.read()
        self.assertEqual(data['rows'][0]['total_points'],28)
        self.assertEqual(data['progress'][0]['points'],26)
        self.assertEqual(data['progress'][0]['team_name'],'MASOIE')
        self.assertIsNone(self.read(False)['progress'][0]['points'])

    def test_window(self):
        before=datetime(2027,1,14,tzinfo=timezone.utc)
        with patch.dict(os.environ,CDO_RANKING_MODE=''):
            self.assertTrue(internal_window(before))
            self.assertFalse(internal_window(datetime(2027,1,15,tzinfo=timezone.utc)))
        with patch.dict(os.environ,CDO_RANKING_MODE='official'):
            self.assertFalse(internal_window(before))
