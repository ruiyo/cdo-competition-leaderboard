from unittest.mock import patch
import json,tempfile,unittest,zipfile,re
from urllib.parse import urlsplit
from pathlib import Path
from test_sync import Fake
from cloud import build
from sync import snapshot
from web import publish, fingerprint
from organizer_rank_28 import produce
from portal import instant,stage,C
class Portal(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name);self.site=self.path/'public'
        self.a=Fake('test')
    def board(self,ov=None,final=False):
        return snapshot(self.a,'test',{'competition_id':9},ov or {},self.path,refresh=True,final=final)
    def test_unordered_aligned_children(self):
        root=self.a.add(1,'Alice',2)
        self.a.add(2,'Bob',4)
        root['children'][:]=root['children'][-2:]+root['children'][:-2]
        self.a.rows.reverse()
        for i in range(101,129):
            from test_sync import fixture
            self.a.values[i]=fixture('test',i-100,i,'a'*64)
        board=self.board(final=True)
        self.assertEqual(self.a.downloads,56)
        by_name={row['team_name']:row for row in board['rows']}
        self.assertEqual(by_name['Bob']['total_points'],56)
        self.assertEqual(by_name['Alice']['total_points'],28)
        for i in range(1,29):
            self.assertEqual(by_name['Alice']['functions']['F'+str(i)]['fitness'],100+i)

    def test_slots(self):
        for i in range(1,5):self.a.add(i,'Alice',i)
        self.a.values[401]['phase']='validation'
        self.assertEqual(self.board(final=True)['rows'][0]['functions']['F1']['fitness'],3)
        self.assertEqual(self.a.downloads,84)
    def test_retry_metadata(self):
        r=self.a.add(1,'Alice',1);r['organization']='Original'
        r['fact_sheet_answers']['public_algorithm_name']='Original algorithm'
        self.a.add(2,'Alice',2,desc='')['organization']='Another'
        data=self.board({'replacements':{'1':'2'}},True)
        self.assertEqual([(r['team_name'],r['algorithm_name']) for r in data['rows']],[('Original','Original algorithm')])
    def test_retry_changed(self):
        for i in (1,2):self.a.add(i,'Alice',1)
        for i in range(201,229):self.a.values[i]['source_tree_sha256']='b'*64
        with self.assertRaisesRegex(ValueError,'Unresolved'):self.board({'replacements':{'1':'2'}},True)
    def test_legacy(self):
        self.a.add(1,'Alice',1)
        for r in self.a.values.values():r.pop('evaluation_version')
        self.assertFalse(self.board()['rows'])
        with self.assertRaisesRegex(ValueError,'Unresolved'):self.board(final=True)
        self.a.track='validation'
        for r in self.a.values.values():r['phase']='validation'
        self.assertEqual(snapshot(self.a,'validation',dict(competition_id=9),{},self.path,True)['rows'][0]['total_points'],28)
    def test_protected_test(self):
        self.a.add(1,'Alice',91234.56789)
        x=self.board();publish(self.site,x)
        for p in (self.site/'test').iterdir():
            txt=p.read_text()
            for k in ('91234','submission_id','team_id','seed_results','algorithm_description','"fitness"','"runs"'):self.assertNotIn(k,txt)
        self.assertNotIn('>Fitness<',(self.site/'test/index.html').read_text())
        self.assertEqual(fingerprint(x),fingerprint(dict(x,updated='other')))
    def test_offline(self):
        self.a.add(1,'A',91)
        reports=[]
        for i,r in self.a.values.items():
            name=f'{i}.json';(self.path/name).write_text(json.dumps(r));reports.append(name)
        m=dict(phase='test',phase_window=dict(start='2019-01-01T00:00:00Z',end='2021-01-01T00:00:00Z'),submissions=[dict(status='complete',submitted_at='2020-01-01T00:00:00Z',team_id='private-team',submission_id='194891',algorithm_description='hidden',reports=reports)])
        f=self.path/'manifest.json';f.write_text(json.dumps(m))
        produce(f,self.path,True)
        for p in self.site.iterdir():
            self.assertNotRegex(p.read_text(),'private-team|194891|submission_id|team_id|"fitness"')
        r.pop('evaluation_version');(self.path/name).write_text(json.dumps(r))
        with self.assertRaises(ValueError):produce(f,self.path,True)
    def test_schedule(self):
        self.assertEqual(stage('test',instant(C['test']['start'])),'Open')
        self.assertEqual(stage('test',instant(C['end'])),'Closed')
    def test_isolation_and_links(self):
        a=Fake('validation');a.add(1,'team',1)
        with patch('cloud.datetime') as clock:
            clock.now.return_value=instant(C['test']['start'])
            build(a,{k:dict(competition_id=9) for k in ('validation','test')},{},self.site)
        self.assertIn('team',(self.site/'validation/index.html').read_text())
        self.assertIn('Sync unavailable',(self.site/'test/index.html').read_text())
        for p in self.site.rglob('*.html'):
            s=p.read_text()
            for link in re.findall(r'(?:href|src)="([^"]+)"',s):
                u=urlsplit(link)
                if u.scheme:continue
                f=(p.parent/u.path).resolve() if u.path else p
                if f.is_dir():f=f/'index.html'
                self.assertTrue(f.is_file(),str(f))
                if u.fragment:self.assertIn('id="'+u.fragment+'"',f.read_text())
        for f in self.site.rglob('*.zip'):
            with zipfile.ZipFile(f) as z:self.assertIsNone(z.testzip())

class Schedule(unittest.TestCase):
    def test_live_dates(self):
        from portal import pages
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)
            (dest/'validation').mkdir()
            (dest/'validation/leaderboard.json').write_text(json.dumps(dict(opens_at='2027-01-15T00:00:00+08:00',closes_at='2027-06-01T00:00:00+08:00')))
            site=dict(pages(dest))
            for f in ('index.html','participate/index.html'):
                self.assertIn('14 Jan 2027, 16:00 UTC',site[dest/f])
                self.assertIn('31 May 2027, 16:00 UTC',site[dest/f])
                self.assertIn('1 May 2027, 00:00 UTC',site[dest/f])
