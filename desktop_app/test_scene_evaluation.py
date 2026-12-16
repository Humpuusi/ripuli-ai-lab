import json, tempfile, unittest, struct
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, Mock
import core, storage, scene_composer as scene, evaluation

def glb(path,n):
    doc={'meshes':[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':0}}]}],'accessors':[{'count':n*3}]}
    data=json.dumps(doc).encode();data+=b' '*(-len(data)%4)
    path.write_bytes(struct.pack('<4sII',b'glTF',2,len(data)+20)+struct.pack('<I4s',len(data),b'JSON')+data)

class LabTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        worker=self.root/'worker';out=worker/'outputs';out.mkdir(parents=True)
        p=patch.multiple(core,WORKER=worker,OUTPUTS=out);p.start();self.addCleanup(p.stop)
        p=patch.object(storage,'DATA',self.root/'data');p.start();self.addCleanup(p.stop)
        self.key='rock:123456abcdef';self.rock=out/'123456abcdef';self.rock.mkdir();glb(self.rock/'rock.glb',80);(self.rock/'rock.blend').write_bytes(b'test');self.original=(self.rock/'rock.glb').read_bytes()
        self.plan=scene.ScenePlan(name='test_scene',placements=[scene.Placement(source=self.key,x=0,y=0,rotation_deg=0,scale=1),scene.Placement(source=self.key,x=1,y=0,rotation_deg=45,scale=.5)])
    def test_scene_constraints(self):
        self.assertEqual(scene.validate(self.plan,scene.catalog()),160)
        for change in ({'source':'../../file'},{'scale':0},{'x':100},{'rotation_deg':float('nan')},{'script':'bad'}):
            with self.assertRaises(ValueError):scene.Placement.model_validate(dict(self.plan.placements[0].model_dump(),**change))
        with self.assertRaisesRegex(ValueError,'Unknown'):scene.validate(self.plan,{})
        with self.assertRaisesRegex(ValueError,'30,000'):scene.validate(self.plan,{self.key:{'triangles':16000}})
    def test_scene_build_isolation(self):
        def fake(exe,script,folder,emit,logname):
            self.assertEqual(script,'scene_builder.py');self.assertEqual((folder/'inputs/0.glb').read_bytes(),self.original);glb(folder/'scene.glb',160);(folder/'scene.blend').write_bytes(b'test')
        with patch.object(core,'run_blender',side_effect=fake):f=scene.build(self.plan,'fake',lambda s:None)
        self.assertEqual(scene.library(),[f]);self.assertEqual((self.rock/'rock.glb').read_bytes(),self.original);self.assertEqual(storage.read_json(f/'report.json',{})['placements'],2)
    def test_failed_scene_excluded(self):
        with patch.object(core,'run_blender',side_effect=RuntimeError('fail')):
            with self.assertRaises(RuntimeError):scene.build(self.plan,'fake',lambda s:None)
        self.assertEqual(scene.library(),[])
    def test_ai_scene_validation(self):
        client=Mock();client.list.return_value.models=[SimpleNamespace(model='test')];client.chat.return_value=SimpleNamespace(done_reason='stop',message=SimpleNamespace(content=self.plan.model_dump_json()))
        with patch.object(core,'client',return_value=client):
            self.assertEqual(scene.suggest('test','rocks',scene.catalog(),4096,1024),self.plan)
            client.chat.return_value.message.content=self.plan.model_copy(update={'placements':[self.plan.placements[0].model_copy(update={'source':'rock:aaaaaaaaaaaa'})]}).model_dump_json()
            with self.assertRaisesRegex(ValueError,'Unknown'):scene.suggest('test','rocks',scene.catalog(),4096,1024)
    def test_exact_scoring(self):
        self.assertTrue(evaluation.check('{"a":true}',{'a':True}));self.assertFalse(evaluation.check('{"a":1}',{'a':True}));self.assertFalse(evaluation.check('{"a":true,"b":0}',{'a':True}));self.assertFalse(evaluation.check('not json',{'a':True}));self.assertIsNone(evaluation.check('anything',None))
    def test_evaluation_persistence(self):
        client=Mock();client.list.return_value.models=[SimpleNamespace(model='test')]
        responses=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(c['expected']) if c['expected'] is not None else 'manual answer'),done_reason='stop',eval_count=50,eval_duration=1_000_000_000) for c in evaluation.CASES]
        client.chat.side_effect=responses+[None]
        with patch.object(core,'client',return_value=client):p,r=evaluation.run(['test'],4096,1024,lambda s:None)
        self.assertTrue(r['complete']);self.assertEqual(len(r['rows']),6);self.assertIn('4/4 exact checks',evaluation.summary(r));self.assertEqual(r['rows'][0]['metrics']['tokens_per_second'],50);self.assertEqual(storage.read_json(p,{}),r)
        self.assertEqual(client.chat.call_args_list[0].kwargs['options']['seed'],42)
    def test_eval_error_is_recorded(self):
        client=Mock();client.list.return_value.models=[SimpleNamespace(model='test')];client.chat.side_effect=RuntimeError('unsupported')
        with patch.object(core,'client',return_value=client):p,r=evaluation.run(['test'],4096,1024,lambda s:None)
        self.assertEqual(len(r['rows']),6);self.assertTrue(all('error' in row for row in r['rows']));self.assertIn('0/4 exact checks',evaluation.summary(r))
    def test_invalid_eval_config(self):
        with self.assertRaises(ValueError):evaluation.run(['a','a'],4096,1024,lambda s:None)
        with self.assertRaises(ValueError):evaluation.run(['a'],4096,4096,lambda s:None)
