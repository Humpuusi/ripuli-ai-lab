import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from types import SimpleNamespace
import core

DATA = dict(name='lake_rock',asset_type='rock',width=.8,depth=.6,height=.35,roughness=.85,color='moss_green',seed=42)

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name);worker=root/'blender_worker';worker.mkdir();out=worker/'outputs';out.mkdir()
        self.patch=patch.multiple(core, ROOT=root, WORKER=worker, OUTPUTS=out, PLAN=out/'rock_plan.json')
        self.patch.start();self.addCleanup(self.patch.stop)
    def test_runtime_context(self):
        general=core.chat_system_prompt(core.GENERAL_SYSTEM,'qwen3.5:4b',.3,8192,4096,True)
        self.assertIn('Temperature: 0.30',general)
        self.assertIn('Requested context window: 8192',general)
        self.assertIn('Thinking requested: ON',general)
        self.assertIn('4096 tokens',general)
        self.assertIn('Do not assume it is about creative software',general)
        creative=core.chat_system_prompt(core.SYSTEM,'qwen3.5:4b',.7,4096,1024,False)
        self.assertIn('Thinking requested: OFF',creative)
        self.assertIn('Blender',creative)
    def test_validate(self):
        self.assertEqual(core.RockAsset.model_validate(DATA).seed,42)
        for change in ({'width':99},{'color':'pink'},{'name':'../x'},{'extra':1},{'roughness':float('nan')}):
            with self.assertRaises(ValueError):core.RockAsset.model_validate({**DATA,**change})
    def test_archive(self):
        core.PLAN.write_text('old',encoding='utf-8');asset=core.RockAsset.model_validate(DATA);core.save_plan(asset)
        self.assertEqual(json.loads(core.PLAN.read_text())['seed'],42)
        self.assertEqual(next((core.OUTPUTS/'plan_history').iterdir()).read_text(),'old')
    def test_plan_and_small_limits(self):
        mock=Mock();mock.list.return_value.models=[SimpleNamespace(model=core.DEFAULT_MODEL)]
        mock.chat.return_value.message.content=json.dumps(DATA)
        with patch.object(core,'client',return_value=mock):
            self.assertEqual(core.plan_asset(core.DEFAULT_MODEL,'small').width,.8)
            self.assertEqual(mock.chat.call_args.kwargs['format']['properties']['width']['maximum'],1.2)
            mock.chat.return_value.message.content=json.dumps({**DATA,'width':2.5})
            with self.assertRaises(ValueError):core.plan_asset(core.DEFAULT_MODEL,'small')
    def test_missing_blender(self):
        with self.assertRaises(FileNotFoundError):core.build_asset(core.RockAsset.model_validate(DATA),'missing.exe',lambda _:None)
        self.assertFalse(core.PLAN.exists())
    def test_build(self):
        exe=core.ROOT/'blender.exe';exe.touch();(core.WORKER/'asset_builder.py').touch()
        def fake_popen(*a,**kw):
            folder=core.OUTPUTS/'new';folder.mkdir();(folder/'rock.blend').write_bytes(b'blend');(folder/'rock.glb').write_bytes(b'glb')
            proc=Mock();proc.__enter__=Mock(return_value=proc);proc.__exit__=Mock(return_value=False);proc.stdout=iter(['ok\n']);proc.wait.return_value=0;return proc
        with patch.object(core.subprocess,'Popen',side_effect=fake_popen):
            folder=core.build_asset(core.RockAsset.model_validate(DATA),str(exe),lambda _:None)
        self.assertEqual(folder,core.latest_output());self.assertTrue((folder/'rock_plan.json').exists());self.assertEqual((folder/'build.log').read_text(),'ok\n')

if __name__=='__main__':unittest.main()
