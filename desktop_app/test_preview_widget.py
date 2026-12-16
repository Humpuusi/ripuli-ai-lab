"""Regression tests with actual Tk and Pillow; skip if no GUI display."""
import gc
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from PIL import Image
from preview_widget import PreviewLabel, open_preview_window

class PreviewTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f'Tk display unavailable: {exc}')
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        self.label = PreviewLabel(self.root, bg='#111923', fg='#9CAFC0')
        self.label.pack()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.a = self.path / 'a.png'
        self.b = self.path / 'b.png'
        Image.new('RGB', (480, 320), 'red').save(self.a)
        Image.new('RGB', (320, 480), 'blue').save(self.b)

    def assert_live_image(self):
        gc.collect()
        self.root.update()
        name = str(self.label.cget('image'))
        self.assertIn(name, self.root.tk.call('image', 'names'))
        self.assertEqual(self.label.cget('text'), '')

    def test_swap_and_clear_repeatedly(self):
        for _ in range(10):
            for path in (self.a, self.b, self.a):
                self.assertIsNone(self.label.set_preview(path))
                self.assert_live_image()
            self.assertIsNone(self.label.set_preview(None))
            gc.collect(); self.root.update()
            self.assertEqual(self.label.cget('image'), '')
            self.assertIsNone(self.label._photo)

    def test_missing_between_build_and_render(self):
        self.label.set_preview(self.a)
        pending = self.path / 'preview.png'
        self.assertIsNone(self.label.set_preview(pending))
        self.assertEqual(self.label.cget('text'), 'No rendered preview')
        Image.new('RGB', (100, 100), 'green').save(pending)
        self.assertIsNone(self.label.set_preview(pending))
        self.assert_live_image()

    def test_corrupt_then_recover(self):
        self.label.set_preview(self.a)
        bad = self.path / 'bad.png'; bad.write_bytes(b'not a png')
        self.assertIsNotNone(self.label.set_preview(bad))
        self.assertEqual(self.label.cget('image'), '')
        self.assertEqual(self.label.cget('text'), 'Preview could not be opened')
        self.assertIsNone(self.label.set_preview(self.b))
        self.assert_live_image()

    def test_full_preview_window(self):
        win=open_preview_window(self.root,self.a)
        gc.collect();self.root.update()
        self.assertIn(str(win._preview_photo),win.tk.call('image','names'))
        self.assertEqual((win._preview_photo.width(),win._preview_photo.height()),(480,320))
        win.destroy();self.root.update()

    def test_aspect_ratio(self):
        self.label.set_preview(self.b)
        self.assertEqual((self.label._photo.width(),self.label._photo.height()),(120,180))

if __name__ == '__main__':
    unittest.main()
