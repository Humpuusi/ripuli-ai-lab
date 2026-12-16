"""Headless regression tests: execute App's event methods against fake widgets."""
import ast
import queue
import tempfile
import time
import traceback
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

class EventTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        tree=ast.parse(Path(__file__).with_name('app.py').read_text(encoding='utf-8'))
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='App')
        methods=[n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name in {'drain','handle_event','record_event_error'}]
        namespace={'queue':queue,'time':time,'traceback':traceback,'HERE':self.root,'ACCENT':'green'}
        cls=ast.ClassDef(name='Harness',bases=[],keywords=[],body=methods,decorator_list=[])
        mod=ast.fix_missing_locations(ast.Module(body=[cls],type_ignores=[]))
        exec(compile(mod,'app.py','exec'),namespace)
        self.app=namespace['Harness']();a=self.app
        a.events=queue.Queue();a.busy=True;a.after=Mock();a.dot=Mock();a.buttons=[Mock(),Mock()]
        a.log=Mock();a.write=Mock();a.update_output=Mock();a.status_text=Mock();a.show_full_preview=Mock()
        status=['Building']
        a.status_text.set.side_effect=lambda v:status.__setitem__(0,v)
        a.status_text.get.side_effect=lambda:status[0]
    def test_preview_exception_does_not_strand_idle(self):
        a=self.app;a.update_output.side_effect=RuntimeError('simulated preview widget error')
        a.events.put(('preview',self.root));a.events.put(('idle',None));a.drain()
        self.assertFalse(a.busy);self.assertEqual(a.status_text.get(),'Error — see ui_error.log')
        self.assertIn('simulated preview widget error',(self.root/'ui_error.log').read_text())
        for b in a.buttons:b.configure.assert_called_with(state='normal')
        a.after.assert_called_once_with(40,a.drain)
    def test_normal_preview_and_idle(self):
        a=self.app;a.events.put(('preview',self.root));a.events.put(('idle',None));a.drain()
        a.update_output.assert_called_once();self.assertFalse(a.busy);self.assertEqual(a.status_text.get(),'Ready')
        self.assertFalse((self.root/'ui_error.log').exists());a.after.assert_called_once();a.show_full_preview.assert_not_called()
    def test_manual_preview_opens_viewer(self):
        a=self.app;a.events.put(('manual_preview',self.root));a.events.put(('idle',None));a.drain()
        a.update_output.assert_called_once();a.show_full_preview.assert_called_once_with(self.root)
        self.assertFalse(a.busy);self.assertEqual(a.status_text.get(),'Ready')
    def test_empty_queue_reschedules(self):
        a=self.app;a.drain();a.after.assert_called_once_with(40,a.drain)
        self.assertTrue(a.busy)

if __name__=='__main__':unittest.main()
