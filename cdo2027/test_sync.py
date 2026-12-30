"""Offline contract tests. All identities and data are synthetic."""
import json, tempfile, io, zipfile, unittest, threading
from urllib.parse import urlsplit,parse_qs
from urllib.request import urlopen
from urllib.error import HTTPError
from pathlib import Path
from sync import snapshot,BASELINES,read
from client import Client
from web import serve,publish
from eligibility_policy import expected_policy,evaluate_seed_eligibility,evaluate_function_eligibility

def fixture(track,f,fitness,digest,invalid=False):
    seeds=[]
    for i in (1,2):
        c=60000000+int(invalid and i==2)
        seeds.append(dict(seed=i,seed_index=i,nodes=20,run_status='complete',fitness=fitness,
                       communication_events_total=1,communicated_population_total=c-1,
                       communication_cost_total=c,disagreement=0,**evaluate_seed_eligibility(0,c,20)))
    return dict(evaluation_version='1.1',schema='cdo.multitask-scoring.v3',status='pass',independently_scored=True,
                phase=track,display_label='F'+str(f),task_id='t%03d'%f,nodes=20,
                source_tree_sha256=digest,budget_per_node=3000000,task_timeout_seconds=43140,
                seeds=[1,2],seed_results=seeds,ranking_eligibility_policy=expected_policy(),
                scores={'F'+str(f)+'_eligible':int(not invalid)},**evaluate_function_eligibility(seeds))

class Fake(Client):
    def __init__(self,track='test'):
        self.track=track;self.rows=[];self.people={};self.values={};self.downloads=0;self.broken=False
    def add(self,n,user,value,orgs=None,desc='example',invalid=False,ref=False):
        self.people[user]=orgs if orgs is not None else []
        row=dict(id=n,owner=user,parent=None,created_when=f'2020-01-{n:02}T00:00:00Z',phase=5,
                 status='Finished',fact_sheet_answers={'algorithm_description':desc},children=[])
        self.rows.append(row)
        for f in range(1,29):
            i=n*100+f
            row['children'].append(i)
            self.rows.append(dict(id=i,phase=5,parent=n,task={'name':f'F{f}'},status='Finished',started_when='a'))
            self.values[i]=fixture(self.track,f,value,next(iter(BASELINES)) if ref else 'a'*64,invalid and f==1)
        return row
    def request(self,url,auth=False,body=None):
        parts=urlsplit(url);q=parse_qs(parts.query)
        if not auth:
            self.downloads+=1
            if self.broken: raise OSError('unavailable')
            r=self.values[int(parts.path[1:])]
            b=io.BytesIO()
            with zipfile.ZipFile(b,'w') as z:
                z.writestr('task_report.json',json.dumps(r))
                z.writestr('scores.json',json.dumps(r['scores']))
            return b.getvalue()
        if 'competitions/' in url:
            return dict(id=9,created_by='admin',collaborators=[],phases=[dict(id=5,start='2019-01-01T00:00:00Z',end='2021-01-01T00:00:00Z',tasks=list(range(28)))])
        if 'download_many' in url:
            return [dict(name=f'sco_res_{i}_phase.zip',url=f'https://storage.invalid/{i}') for i in body['pks']]
        rows=self.rows if 'submissions/' in url else [dict(id=i,username=u,organizations=o,email='secret@example.invalid') for i,(u,o) in enumerate(self.people.items())]
        i=(int(q['page'][0])-1)*100
        return dict(count=len(rows),results=rows[i:i+100],next='more' if i+100<len(rows) else None)

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.api=Fake();self.ov={}
    def run_sync(self,final=False):
        return snapshot(self.api,self.api.track,{'competition_id':9},self.ov,self.root/'private',final=final)
    def test_dynamic_ties_and_baseline(self):
        a=self.api;a.add(1,'A',1);a.add(2,'B',2);a.add(3,'C',2);a.add(4,'admin',0,ref=True)
        d=self.run_sync()
        self.assertEqual([x['total_points'] for x in d['rows']],[84,42,42,None])
        self.assertEqual(a.downloads,112)
        self.run_sync();self.assertEqual(a.downloads,112)
        a.add(5,'D',5,invalid=True);rows=self.run_sync()['rows']
        self.assertEqual(a.downloads,140)
        self.assertEqual(rows[0]['total_points'],111)
        self.assertEqual(rows[3]['functions']['F1']['points'],0)
        self.assertEqual(rows[3]['functions']['F2']['points'],1)
        a.rows[1]['started_when']='restarted';self.run_sync();self.assertEqual(a.downloads,141)
    def test_selection_and_failure(self):
        a=self.api;a.add(1,'a',1,['team']);a.add(2,'b',5,['team']);a.add(3,'b',0,['team'],desc='');a.add(4,'a',0,['team'])
        self.assertEqual(self.run_sync()['rows'][0]['functions']['F2']['fitness'],5)
        a.rows[30]['status']='Failed'
        d=self.run_sync();self.assertEqual(d['pending_count'],1)
        self.assertEqual(d['rows'][0]['functions']['F2']['fitness'],1)
        with self.assertRaises(ValueError):self.run_sync(True)
        self.ov={'rejected':['2']}
        self.assertFalse(self.run_sync(True)['provisional'])
    def test_pending_then_finished(self):
        a=self.api;r=a.add(1,'Alice',2);r['status']='Running'
        self.assertEqual(self.run_sync()['pending_count'],1)
        r['status']='Finished';self.assertEqual(len(self.run_sync()['rows']),1)
        a.broken=True
        with self.assertRaises(ValueError):self.run_sync(True)
    def test_team_and_retry(self):
        a=self.api;a.add(1,'x',3,['A','B']);a.add(2,'x',9,['A','B'])
        self.assertEqual(self.run_sync()['pending_count'],2)
        self.ov={'teams':{'x':'A'},'replacements':{'1':'2'}}
        self.assertEqual(self.run_sync()['rows'][0]['functions']['F1']['fitness'],9)
    def test_validation_and_web(self):
        self.api=Fake('validation');a=self.api
        for n in range(1,5):a.add(n,'<Demo>',n,desc='')
        d=self.run_sync();self.assertEqual(d['rows'][0]['functions']['F1']['fitness'],4)
        path=self.root/'public';publish(path,d)
        raw=(path/'validation/leaderboard.json').read_text()
        for key in ['secret@','submission_id','seed_results','source_tree_sha256','team_id','task_id']:
            self.assertNotIn(key,raw)
        server=serve(path,0);threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            base=f'http://127.0.0.1:{server.server_port}/'
            with urlopen(base+'validation/') as r:self.assertIn(b'&lt;Demo&gt;',r.read())
            with self.assertRaises(HTTPError):urlopen(base+'private/audit.json')
        finally:server.shutdown();server.server_close()
    def test_boundary(self):
        for n in [20,40,81]:
            for d,c,expect in [(0,3000000*n,True),(0,3000000*n+1,False),(.001,0,False)]:
                self.assertEqual(evaluate_seed_eligibility(d,c,n)['eligible_for_ranking'],expect)
    def test_tamper(self):
        self.api.add(1,'x',3)
        self.api.values[101]['valid_fitness']=1
        with self.assertRaises(ValueError):self.run_sync()
    def test_missing_team_info(self):
        self.api.add(1,'x',1);self.api.people.clear()
        self.assertEqual(self.run_sync()['pending_count'],1)

if __name__=='__main__':unittest.main()
