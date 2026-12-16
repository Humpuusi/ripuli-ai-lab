import unittest,tempfile,json
from unittest.mock import Mock,patch
from pathlib import Path
import research as r
class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=patch.object(r.storage,'DATA',Path(tmp.name))
        p.start()
        self.addCleanup(p.stop)
        self.panel=Mock()
        self.panel.a.busy=False
        self.e=r.Engine(self.panel,None)
        self.j=r.new_job(['local'],4096,1024,1,'Kohai FI')
        self.path=self.e.folder/'test.json'
        self.e.jobs.append((self.path,self.j))
    def test_resume(self):
        with patch.object(r.core,'ensure_local'), patch.object(r.core,'client') as client:
            response=client().chat.return_value
            response.message.content=json.dumps(self.j['tasks'][0]['expected'])
            response.eval_count=0
            for k in ('total_duration','load_duration','prompt_eval_count','prompt_eval_duration','eval_duration','done_reason'):setattr(response,k,None)
            self.e.receive(r.execute(self.j['tasks'][0],self.j['settings']))
        e=r.Engine(self.panel,None)
        self.assertFalse(e.running)
        self.assertTrue(e.jobs[0][1]['rows'][0]['passed'])
        self.assertEqual(e.jobs[0][1]['tasks'][1]['id'],'finglish')
    def test_end(self):
        self.e.start()
        for t in self.j['tasks']:self.e.receive(dict(t,case=t['id'],passed=None))
        self.assertFalse(self.e.running)
        self.assertFalse(r.Engine(self.panel,None).jobs)
    def test_idle(self):
        self.e.start()
        self.e.mode='Idle only'
        with patch.object(r,'idle_seconds',return_value=3):self.e.tick()
        self.panel.a.start.assert_not_called()
    def test_error_stop(self):
        self.j['tasks']*=2
        self.e.start()
        for t in self.j['tasks'][:3]:self.e.receive(dict(t,case=t['id'],error='offline'))
        self.assertFalse(self.e.running)
    def test_limits(self):
        with self.assertRaises(ValueError):r.new_job([],4096,512,1,'Creative')
    def test_failed_write(self):
        with patch.object(r,'save',side_effect=OSError):
            with self.assertRaises(OSError):self.e.receive({})
        self.assertFalse(self.j['rows'])
