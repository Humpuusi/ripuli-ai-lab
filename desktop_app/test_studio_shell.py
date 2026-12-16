"""Shell integration checks with native Tk frames and mocked CTk nav buttons.
Full CustomTkinter rendering remains a manual Windows acceptance test.
"""
import ast
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import Mock
import core
from studio_shell import PAGES, VERSION, context_status, nav_icon

class StudioShellTests(unittest.TestCase):
    def test_page_registry_and_icons(self):
        names=[name for name,_ in PAGES]
        self.assertEqual(names,['Chat','Asset Studio','Nature Studio','Scenes','Knowledge','Evaluation','Settings'])
        for name in names:
            img=nav_icon(name,'#72DFC3');self.assertEqual(img.size,(72,72));self.assertEqual(img.mode,'RGBA');self.assertIsNotNone(img.getbbox())
    def test_runtime_version_and_existing_custom_prompt(self):
        base='Kohai custom prompt. Do not overwrite.'
        text=core.chat_system_prompt(base,'different-local-model',.3,8192,2048,False)
        self.assertTrue(text.startswith(base));self.assertIn('v'+VERSION,text);self.assertIn('Selected model: different-local-model',text)
    def test_context_summary_no_invented_token_count(self):
        self.assertIn('No chat request',context_status(None))
        snapshot=dict(system='abc å',model='test',profile='Creative',context=8192,budget=2048,knowledge='Guide: included')
        text=context_status(snapshot)
        self.assertIn('5 characters (not a token count)',text);self.assertIn('8,192 tokens',text);self.assertIn('Guide: included',text);self.assertIn('not proof of model processing',text)
    def test_all_pages_created_and_no_old_tab_references(self):
        tree=ast.parse(Path(__file__).with_name('app.py').read_text(encoding='utf-8'))
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='App')
        methods={n.name for n in cls.body if isinstance(n,ast.FunctionDef)}
        self.assertTrue({'make_settings','make_knowledge','show_page','inspect_context','make_workspace'} <= methods)
        self.assertFalse(any(isinstance(n,ast.Attribute) and n.attr=='tabs' for n in ast.walk(cls)))
    def test_navigation_keeps_widget_instances_and_draft(self):
        try:root=tk.Tk()
        except tk.TclError as exc:self.skipTest(str(exc))
        self.addCleanup(root.destroy)
        tree=ast.parse(Path(__file__).with_name('app.py').read_text(encoding='utf-8'))
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='App')
        method=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='show_page')
        ns={'ACCENT':'mint','MUTED':'gray','messagebox':Mock()}
        exec(compile(ast.Module(body=[method],type_ignores=[]),'app.py','exec'),ns)
        app=Mock();app.pages={n:tk.Frame(root) for n,_ in PAGES};app.nav_buttons={n:Mock() for n,_ in PAGES};app.nav_images={n:{'active':'active','normal':'normal'} for n,_ in PAGES}
        draft=tk.Text(app.pages['Chat']);draft.pack();draft.insert('1.0','unsent draft')
        for name,_ in PAGES:
            ns['show_page'](app,name);root.update_idletasks()
            self.assertEqual(app.active_page,name)
            self.assertEqual([n for n,p in app.pages.items() if p.winfo_manager()=='grid'],[name])
            app.nav_buttons[name].configure.assert_called_with(fg_color='#223B40',text_color='mint',image='active')
        ns['show_page'](app,'Chat');self.assertEqual(draft.get('1.0','end-1c'),'unsent draft');app.refresh_knowledge.assert_called_once()
        with self.assertRaises(ValueError):ns['show_page'](app,'unknown')

if __name__=='__main__':unittest.main()
