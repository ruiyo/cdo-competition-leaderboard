import hashlib,io,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from cloud import build
from portal import instant,ROOT
from sync import BASELINES
from test_sync import Fake
from web import public_copy

class Trial(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        self.api=Fake('test')
        self.opt=dict(competition_id=9,auto_internal=True,official_start='2027-05-01T00:00:00Z')
        original=self.api.request
        self.public=False
        def request(url,auth=False,body=None):
            data=original(url,auth,body)
            if auth and 'competitions/' in url:
                data['published']=self.public
                data['phases'][0].update(start='2026-12-01T00:00:00Z',end='2027-05-31T16:00:00Z')
            return data
        self.api.request=request
    def add(self,i,user='admin',key=0,official=False):
        root=self.api.add(i,user,i)
        root['created_when']='2027-05-01T00:00:00Z' if official else '2026-12-20T01:00:00Z'
        if key is not None:
            for j in root['children']:self.api.values[j]['source_tree_sha256']=list(BASELINES)[key]
        return root
    def site(self,after=False,override=None):
        d=instant(self.opt['official_start'] if after else '2027-04-30T23:59:59Z')
        path=self.home/('official' if after else 'trial')
        with patch('cloud.datetime') as c,patch('sync.datetime') as s,patch('builtins.print'):
            c.now.return_value=s.now.return_value=d
            build(self.api,{'test':self.opt},{'test':override or {}},path)
        return json.loads((path/'test/leaderboard.json').read_text())
    def test_verified_only_and_switch(self):
        self.add(1);self.add(2,key=1)
        self.add(3,'nonowner',0)
        self.add(4,key=None)['fact_sheet_answers']['public_algorithm_name']='MASOIE'
        self.add(5,'participant',None,True)
        x=self.site(override={'references':{'3':'fake','4':'CCSA-DES'}})
        self.assertFalse(x['internal'])
        self.assertTrue(x['upcoming'])
        self.assertEqual(x['rows'],[])
        self.assertEqual(self.api.downloads,0)
        page=(self.home/'trial/test/index.html').read_text()
        self.assertIn('class="status">Upcoming',page)
        self.assertNotIn('Internal Testing',page)
        for p in (self.home/'trial/test').iterdir():
            for k in ('nonowner','participant,','"fitness"','"runs"','source_tree_sha256','seed_results','submission_id'):
                self.assertNotIn(k,p.read_text())
        self.public=True
        y=self.site(True)
        self.assertFalse(y['internal'])
        self.assertEqual([(r['team_name'],r['rank'],r['total_points']) for r in y['rows']],
                         [('participant',1,28),('CCSA-DES',None,None),('MASOIE',None,None)])
    def test_private_after_open(self):
        with self.assertRaisesRegex(ValueError,'All active feeds failed'):self.site(True)
    def test_empty_or_unfinished(self):
        self.add(1)['status']='Running'
        self.add(2,key=1)
        for i in range(201,229):self.api.values[i].pop('evaluation_version')
        x=self.site()
        self.assertEqual((x['rows'],x['progress'],x['pending_count']),([],[],0))
        self.assertIn('Verified points will appear after opening',(self.home/'trial/test/index.html').read_text())
    def test_fail_closed(self):
        self.assertFalse(public_copy(dict(phase='test',upcoming=True,internal=True,rows=[{'team_name':'MASOIE'}]))['rows'])
    def test_release_hashes(self):
        h=lambda b:hashlib.sha256(b).hexdigest()
        with zipfile.ZipFile(ROOT/'assets/starting-kit.zip') as kit:
            for sha,name in BASELINES.items():
                with zipfile.ZipFile(io.BytesIO(kit.read('CEC2027_CDO_'+name+'.zip'))) as z:
                    contents=[[k,h(z.read(k))] for k in sorted(z.namelist(),key=Path) if not k.endswith('/')]
                    self.assertEqual(h(json.dumps(contents,separators=(',',':')).encode()),sha)
