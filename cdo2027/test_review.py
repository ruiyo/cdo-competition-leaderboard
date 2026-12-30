import unittest, tempfile
from pathlib import Path
from test_sync import Fake, snapshot
from eligibility_policy import evaluate_function_eligibility

class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.api=Fake()
        self.api.add(1,'Alice',1)
        self.api.add(2,'Alice',2)
    def board(self, final=False, **overrides):
        return snapshot(self.api,'test',dict(competition_id=9),overrides,self.folder,refresh=True,final=final)
    def test_empty_root(self):
        for i in range(201,229):
            r=self.api.values[i]
            for s in r['seed_results']:
                s.update(run_status='invalid',eligible_for_ranking=False,fitness=None,ineligibility_reasons=['compile'])
            r.update(**evaluate_function_eligibility(r['seed_results']))
        data=self.board()
        self.assertEqual(data['pending_count'],1)
        self.assertEqual(data['rows'][0]['total_points'],28)
        with self.assertRaisesRegex(ValueError,'Unresolved'):
            self.board(True,approved_activity=['2'])
        self.assertEqual(self.board(True,rejected=['2'])['rows'][0]['total_points'],28)
    def test_minimal_activity(self):
        from eligibility_policy import evaluate_seed_eligibility
        for i in range(201,229):
            r=self.api.values[i]
            for s in r['seed_results']:
                s.update(fes_total=60,communication_events_total=0,communicated_population_total=0,
                         communication_cost_total=0,**evaluate_seed_eligibility(0,0,20))
            r.update(**evaluate_function_eligibility(r['seed_results']))
        self.assertEqual(self.board()['pending_count'],1)
        self.assertEqual(self.board(True,approved_activity=['2'])['pending_count'],0)
    def test_mixed_test_versions(self):
        self.api.add(3,'Bob',4)
        for i in range(301,329):
            self.api.values[i]['evaluation_version']='1.0'
        self.assertEqual(self.board()['pending_count'],1)
        with self.assertRaisesRegex(ValueError,'Unresolved'):
            self.board(True)
