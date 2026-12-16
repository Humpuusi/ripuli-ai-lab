import json,struct,tempfile,unittest,math
from pathlib import Path
from collections import Counter
from types import SimpleNamespace
from unittest.mock import patch,Mock
import nature, nature_geometry as geo, core, storage, knowledge

class NatureTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        worker=self.root/'blender_worker';worker.mkdir();out=worker/'outputs';out.mkdir()
        p=patch.multiple(core,WORKER=worker,OUTPUTS=out);p.start();self.addCleanup(p.stop)
        p=patch.object(storage,'DATA',self.root/'data');p.start();self.addCleanup(p.stop)
        self.exe=self.root/'blender.exe';self.exe.touch()
    def test_bounds_and_closed_triangles(self):
        for kind in ('flower','mushroom'):
            for detail in (5,9):
                plan=nature.default_plan(kind).model_copy(update={'detail':detail}).model_dump()
                v,f,m=geo.geometry(plan);self.assertEqual(len(f),len(m));self.assertLessEqual(len(f),1800)
                dims=[max(p[i] for p in v)-min(p[i] for p in v) for i in range(3)]
                self.assertAlmostEqual(dims[2],plan['height']);self.assertAlmostEqual(max(dims[:2]),plan['spread']);self.assertAlmostEqual(min(p[2] for p in v),0)
                edges=Counter();oriented=Counter()
                for a,b,c in f:
                    self.assertEqual(len({a,b,c}),3);self.assertTrue(all(0<=i<len(v) for i in (a,b,c)))
                    for i,j in ((a,b),(b,c),(c,a)):edges[tuple(sorted((i,j)))]+=1;oriented[(i,j)]+=1
                    u=[v[b][i]-v[a][i] for i in range(3)];w=[v[c][i]-v[a][i] for i in range(3)]
                    cross=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]]
                    self.assertGreater(sum(x*x for x in cross),1e-20)
                self.assertEqual(set(edges.values()),{2});self.assertTrue(all(oriented[(b,a)]==count for (a,b),count in oriented.items()))
                self.assertTrue(set(m)<=geo.PALETTES['natural'].keys())
    def test_seed_determinism_and_palette_separation(self):
        plan=nature.default_plan('flower').model_dump();a=geo.geometry(plan)
        self.assertEqual(a,geo.geometry(plan));self.assertNotEqual(a,geo.geometry(dict(plan,seed=43)))
        self.assertEqual(a,geo.geometry(dict(plan,palette='aurora')));self.assertNotEqual(geo.PALETTES['natural'],geo.PALETTES['aurora'])
    def test_strict_schema(self):
        p=nature.default_plan('flower').model_dump()
        for data in (dict(p,height=99),dict(p,name='../x'),dict(p,detail=10),dict(p,palette='rainbow'),dict(p,seed='42'),dict(p,script='x'),{k:v for k,v in p.items() if k!='palette'}):
            with self.assertRaises(ValueError):nature.NaturePlan.model_validate(data)
    def test_ai_plan_and_memory(self):
        note=knowledge.add_note('soft violet petals','flower')
        s=knowledge.retrieve('flower',enabled=True);mock=Mock();mock.list.return_value.models=[SimpleNamespace(model='test')]
        mock.chat.return_value=SimpleNamespace(done_reason='stop',message=SimpleNamespace(content=nature.default_plan('flower').model_dump_json()))
        with patch.object(core,'client',return_value=mock):
            self.assertEqual(nature.plan_asset('test','flower','flower',8192,2048,s).asset_type,'flower')
            self.assertIn(note['id'],mock.chat.call_args.kwargs['messages'][1]['content'])
            self.assertEqual(mock.chat.call_args.kwargs['format']['properties']['asset_type']['enum'],['flower'])
            mock.chat.return_value.message.content=nature.default_plan('mushroom').model_dump_json()
            with self.assertRaisesRegex(ValueError,'wrong generator'):nature.plan_asset('test','flower','flower',8192,2048,s)
            mock.chat.return_value.done_reason='length'
            with self.assertRaisesRegex(ValueError,'Truncated'):nature.plan_asset('test','flower','flower',8192,2048,s)
    def fake_build(self,exe,script,folder,emit,logname):
        self.assertEqual(script,'nature_builder.py');self.assertTrue((folder/'nature_plan.json').exists())
        (folder/'nature.blend').write_bytes(b'fake blend');(folder/'report.json').write_text('{"triangles": 1}')
        doc={'meshes':[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':0}}]}],'accessors':[{'count':3}]}
        j=json.dumps(doc).encode();j+=b' '*(-len(j)%4)
        (folder/'nature.glb').write_bytes(struct.pack('<4sII',b'glTF',2,20+len(j))+struct.pack('<I4s',len(j),b'JSON')+j)
    def test_build_isolated_and_snapshot(self):
        s=knowledge.retrieve('flower',enabled=True)
        with patch.object(core,'run_blender',side_effect=self.fake_build):
            a=nature.build(nature.default_plan('flower'),self.exe,lambda _:None,s)
            b=nature.build(nature.default_plan('mushroom'),self.exe,lambda _:None)
        self.assertNotEqual(a,b);self.assertEqual(set(nature.library()),{a,b});self.assertEqual(core.asset_library(),[])
        self.assertEqual(storage.read_json(a/'knowledge_used.json',None),s);self.assertFalse((b/'knowledge_used.json').exists())
        with patch.object(core,'run_blender',side_effect=RuntimeError('preview error')):
            with self.assertRaises(RuntimeError):nature.render(a,self.exe,lambda _:None)
        self.assertIn(a,nature.library())
    def test_failure_is_excluded(self):
        with patch.object(core,'run_blender',side_effect=RuntimeError('build fail')):
            with self.assertRaises(RuntimeError):nature.build(nature.default_plan('flower'),self.exe,lambda _:None)
        self.assertEqual(nature.library(),[]);self.assertTrue(next(nature.outputs().iterdir()).joinpath('.incomplete').exists())
