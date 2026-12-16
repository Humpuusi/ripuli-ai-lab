"""Persistence and recovery regressions; no local user data is accessed."""
import ast
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import storage

class StableReleaseTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        p=patch.object(storage,'DATA',self.root);p.start();self.addCleanup(p.stop)
    def test_custom_prompt_roundtrip(self):
        cfg={'prompts':{'General':'mie :D\nKohai – custom prompt','Creative':'Original prompt'},'temperature':.3}
        storage.save_settings(cfg);self.assertEqual(storage.settings(),cfg)
        self.assertEqual(list(self.root.glob('settings.recovery*')),[])
    def test_corrupt_settings_backup(self):
        path=self.root/'settings.json';path.write_bytes(b'{broken')
        storage.save_settings({'prompts':{'General':'new'}})
        self.assertEqual(storage.settings()['prompts']['General'],'new')
        backup=list(self.root.glob('settings.recovery-*.json'));self.assertEqual(len(backup),1)
        self.assertEqual(backup[0].read_bytes(),b'{broken')
    def test_malformed_chat_does_not_hide_good_chat(self):
        good=storage.new_id();bad=storage.new_id()
        storage.save_chat(good,'General','model',[{'role':'user','content':'hello'}])
        storage.atomic_json(storage.chat_path(bad),{'id':bad,'profile':'General','messages':[42],'updated':'2026'})
        with self.assertRaises(ValueError):storage.get_chat(bad)
        self.assertEqual([x['id'] for x in storage.list_chats()],[good])
        self.assertTrue(storage.chat_path(bad).exists())
    def test_invalid_chat_id(self):
        for value in (42, None, '../secret', []):
            with self.assertRaises(ValueError):storage.get_chat(value)
    def method(self,name):
        tree=ast.parse(Path(__file__).with_name('app.py').read_text(encoding='utf-8'))
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='App')
        method=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name==name)
        ns={'storage':storage,'Path':Path};exec(compile(ast.Module(body=[method],type_ignores=[]),'app.py','exec'),ns)
        return ns[name]
    def test_restore_custom_prompt_even_with_bad_temperature_and_history(self):
        ident=storage.new_id();storage.atomic_json(storage.chat_path(ident),['bad'])
        storage.save_settings({'temperature':'invalid','context':[],'profile':'General','chat_id':ident,'prompts':{'General':'custom Kohai prompt'}})
        a=Mock();a.profile.get.return_value='General';a.profile_prompts={'General':'default','Creative':'original'}
        self.method('restore_settings')(a)
        self.assertEqual(a.profile_prompts['General'],'custom Kohai prompt');a.temp.set.assert_not_called()
        self.assertIn('left untouched',a.storage_warning);self.assertTrue(storage.chat_path(ident).exists())
    def test_failed_chat_restores_message_and_image(self):
        a=Mock();a.messages=[{'role':'user','content':'retry me','images':['image.png']}];a.prompt.get.return_value='';a.attachment=None
        self.method('handle_event')(a,'chat_failed',None)
        self.assertEqual(a.messages,[]);a.prompt.insert.assert_called_once_with('1.0','retry me');self.assertEqual(a.attachment,'image.png')
    def test_failed_chat_does_not_overwrite_new_draft(self):
        a=Mock();a.messages=[{'role':'user','content':'failed'}];a.prompt.get.return_value='new draft';a.attachment=None
        self.method('handle_event')(a,'chat_failed',None)
        a.prompt.insert.assert_not_called();self.assertEqual(a.messages,[])
