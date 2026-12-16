import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from types import SimpleNamespace
import core
import storage
from PIL import Image
from test_core import DATA

class StudioTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.out=self.root/'outputs';self.out.mkdir()
        p=patch.multiple(core,ROOT=self.root,OUTPUTS=self.out,PLAN=self.out/'rock_plan.json');p.start();self.addCleanup(p.stop)
        p=patch.object(storage,'DATA',self.root/'data');p.start();self.addCleanup(p.stop)
        self.exe=self.root/'blender.exe';self.exe.touch()
    def fake_build(self,exe,script,folder,emit,logname):
        self.assertEqual(script,'studio_builder.py')
        self.assertTrue((folder/'rock_plan.json').is_file())
        for f in ('rock.blend','rock.glb','report.json'):(folder/f).write_text('test')
    def test_isolated_jobs(self):
        core.PLAN.write_text('legacy')
        with patch.object(core,'run_blender',side_effect=self.fake_build):
            a=core.build_studio(core.RockAsset.model_validate(DATA),self.exe,lambda _:None,True)
            b=core.build_studio(core.RockAsset.model_validate(DATA),self.exe,lambda _:None,True)
        self.assertNotEqual(a,b);self.assertEqual(core.PLAN.read_text(),'legacy');self.assertEqual(len(core.asset_library()),2)
        self.assertEqual(core.RockAsset.model_validate_json((a/'rock_plan.json').read_text()),core.RockAsset.model_validate(DATA))
        self.assertEqual(json.loads((a/'rock_plan.json').read_text())['material_style'],'solid')
    def test_small_limits_on_build(self):
        with self.assertRaises(ValueError):core.build_studio(core.RockAsset.model_validate({**DATA,'width':2}),self.exe,lambda _:None,True)
        self.assertEqual(list(self.out.iterdir()),[])
    def test_preview_failure_preserves_build(self):
        with patch.object(core,'run_blender',side_effect=self.fake_build):a=core.build_studio(core.RockAsset.model_validate(DATA),self.exe,lambda _:None)
        with patch.object(core,'run_blender',side_effect=RuntimeError('render failure')):
            with self.assertRaises(RuntimeError):core.render_preview(a,self.exe,lambda _:None)
        self.assertIn(a,core.asset_library())
    def test_review_uses_selected_preview(self):
        with patch.object(core,'run_blender',side_effect=self.fake_build):a=core.build_studio(core.RockAsset.model_validate(DATA),self.exe,lambda _:None)
        (a/'preview.png').write_bytes(b'fake')
        mock=Mock();mock.list.return_value.models=[SimpleNamespace(model=core.DEFAULT_MODEL)];mock.chat.return_value.message.content='Test review'
        with patch.object(core,'client',return_value=mock):self.assertEqual(core.review_asset(core.DEFAULT_MODEL,a),'Test review')
        self.assertEqual(mock.chat.call_args.kwargs['messages'][1]['images'],[str(a/'preview.png')]);self.assertEqual((a/'ai_review.txt').read_text(),'Test review')
    def test_settings_chat_roundtrip(self):
        storage.save_settings({'temperature':.3,'profile':'Creative'})
        self.assertEqual(storage.settings()['profile'],'Creative')
        id=storage.new_id();messages=[{'role':'user','content':'Hello'}]
        storage.save_chat(id,'General',core.DEFAULT_MODEL,messages)
        self.assertEqual(storage.get_chat(id)['messages'],messages);self.assertEqual(len(storage.list_chats()),1)
        with self.assertRaises(ValueError):storage.get_chat('../bad')
    def test_attachment_copy(self):
        source=self.root/'original.png';Image.new('RGB',(1400,800),'red').save(source)
        target=Path(storage.attach_image(source));self.assertNotEqual(source,target)
        with Image.open(target) as im:self.assertEqual(im.width,1024)
        self.assertTrue(source.is_file())
if __name__=='__main__':unittest.main()
