import os, tempfile, unittest
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
from sync import internal_window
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
        start=datetime(2027,1,15,tzinfo=timezone.utc)
        before=datetime(2027,1,14,tzinfo=timezone.utc)
        with patch.dict(os.environ,CDO_RANKING_MODE=''):
            self.assertTrue(internal_window(before,start))
            self.assertFalse(internal_window(start,start))
        with patch.dict(os.environ,CDO_RANKING_MODE='official'):
            self.assertFalse(internal_window(before,start))

    def test_preopening_allowlist_and_official_switch(self):
        self.api.add(3,'stranger',0,ref=True)
        self.api.add(4,'admin',0)
        self.api.add(5,'admin',0,ref=True)['status']='Running'
        self.api.add(6,'team',8)['created_when']='2020-01-11T00:00:00Z'
        discover=self.api.discover
        def shifted(*args):
            creator,phase,teams,items=discover(*args)
            phase['start']='2020-01-10T00:00:00Z'
            return creator,phase,teams,items
        self.api.discover=shifted
        def at(day):
            with patch('sync.datetime') as clock, patch.dict(os.environ,CDO_RANKING_MODE=''):
                clock.now.return_value=datetime(2020,1,day,tzinfo=timezone.utc)
                return snapshot(self.api,'validation',dict(competition_id=9,auto_internal=True),{},self.root)
        # Add the real team only after opening.
        later=self.api.rows[-29:]
        del self.api.rows[-29:]
        before=at(9)
        self.assertTrue(before['internal'])
        self.assertIn('Upcoming',render(before,False,['validation']))
        self.assertIn('10 Jan 2020, 00:00 UTC',render(before,False,['validation']))
        self.assertEqual([r['total_points'] for r in before['rows']],[55,27])
        self.assertEqual(before['progress'],[])
        after=at(10)
        self.assertFalse(after['internal'])
        self.assertIn('Reference Baseline',render(after,False,['validation']))
        self.assertEqual(len(after['rows']),2)
        self.api.rows.extend(later)
        rows=at(12)['rows']
        self.assertEqual(len(rows),3)
        self.assertEqual((rows[0]['team_name'],rows[0]['total_points']),('team',28))
        for row in rows[1:]:
            self.assertTrue(row['is_baseline'])
            self.assertIsNone(row['rank'])
            self.assertIsNone(row['total_points'])
            self.assertIsNone(row['functions']['F1']['points'])
            self.assertIsNotNone(row['functions']['F2']['fitness'])
