import unittest,tempfile,json
from pathlib import Path
from test_sync import Fake
from sync import snapshot
from design import render

class Progress(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.api=Fake('validation')
        self.root=Path(d.name)
        self.api.add(1,'B',1)
        self.r=self.api.add(2,'<A>',1)
        self.r['status']='Running'
        self.api.rows[-1]['status']='Running'

    def read(self):
        return snapshot(self.api,self.api.track,{'competition_id':9},{},self.root)

    def test_partial(self):
        data=self.read()
        p=data['progress'][0]
        self.assertEqual((p['verified'],p['points'],p['functions']['F28']['status']),(27,40.5,'Running'))
        self.assertEqual(p['functions']['F1']['cost'],3000000)
        self.assertEqual(data['rows'][0]['total_points'],28)
        self.assertTrue('&lt;A&gt;' in render(data,False,['validation']))
        for k in ['seed_results','source_tree_sha256','submission_id','task_id','secret@']:
            self.assertNotIn(k,json.dumps(data))
        self.r['status']=self.api.rows[-1]['status']='Finished'
        data=self.read()
        self.assertEqual(data['progress'],[])
        self.assertEqual(data['rows'][0]['total_points'],42)

    def test_failure(self):
        self.api.rows[-2]['status']='Failed'
        p=self.read()['progress'][0]
        self.assertEqual((p['failed'],p['verified'],p['functions']['F27']['status']),(1,26,'Failed'))

    def test_hidden(self):
        self.api.track='test'
        for r in self.api.values.values():r['phase']='test'
        self.assertFalse(self.read()['progress'])

    def test_replacement(self):
        self.r['owner']='B'
        self.assertEqual(self.read()['progress'][0]['points'],27)

    def test_mismatch(self):
        self.api.values[202]['source_tree_sha256']='c'*64
        self.assertEqual(self.read()['progress'][0]['verified'],0)

    def test_same_owner(self):
        self.api.add(3,'<A>',2)['status']='Running'
        self.api.rows[-2]['status']='Pending'
        data=self.read()
        self.assertEqual([p['attempt'] for p in data['progress']],[2,1])
        self.assertEqual(len(data['rows']),1)
        self.assertEqual(render(data,False,['validation']).count('<details>'),2)

    def test_metrics_exports(self):
        import csv
        from web import publish
        self.api.add(3,'admin',1,ref=True,invalid=True)
        data=self.read()
        entry=data['rows'][-1]
        self.assertTrue(entry['is_baseline'])
        self.assertEqual(entry['functions']['F1']['runs'][1]['cost'],3000000.05)
        self.assertFalse(entry['functions']['F1']['eligible'])
        self.assertEqual(entry['functions']['F1']['runs'][0]['disagreement'],0)
        self.assertEqual(data['progress'][0]['functions']['F1']['runs'][0]['system_cost'],60000000)
        publish(self.root,data)
        with (self.root/'validation/leaderboard.csv').open(encoding='utf-8-sig') as stream:
            row=list(csv.DictReader(stream))[-1]
            self.assertEqual(row['F1_run2_cost_per_node'],'3000000.05')
        html=(self.root/'validation/index.html').read_text()
        self.assertTrue('3,000,000.05' in html and 'Max. System Disagreement' in html and 'System Disagreement' in html)

    def test_boundary(self):
        from design import metric
        self.assertIn('class="over"',metric(.001,'disagreement'))
        self.assertNotIn('class="over"',metric(3000000,'cost'))
        self.assertNotIn('class="over"',metric(.00099999,'disagreement'))

    def test_public_algorithm_only(self):
        a=self.api.rows[0]['fact_sheet_answers']
        a['algorithm_description']='private notes'
        self.assertIsNone(self.read()['rows'][0]['algorithm_name'])
        a['public_algorithm_name']='<Published>'
        data=self.read()
        html=render(data,False,['validation'])
        self.assertTrue('&lt;Published&gt;' in html and 'private notes' not in html)
        self.assertTrue(all(x in html for x in ['Validation Leaderboard','Overall Ranking','Per-Function Scores','System Disagreement','Communication Cost','Submission Progress']))
        self.assertEqual(html.count('<section data-view'),5)
