"""Native Tk image holder; all calls must be made on the GUI thread."""
import tkinter as tk
from pathlib import Path
from PIL import Image, ImageTk

class PreviewLabel(tk.Label):
    def __init__(self, master, **kwargs):
        super().__init__(master, text='No rendered preview', font=('Segoe UI', 10),
                         borderwidth=0, highlightthickness=0, compound='center', **kwargs)
        self._photo = None

    def clear_preview(self, text='No rendered preview'):
        # Unbind the Tk image BEFORE releasing its Python owner.
        self.configure(image='', text=text)
        self._photo = None

    def set_preview(self, path):
        """Return an error message on failed decode; missing files are normal."""
        if path is None or not Path(path).is_file():
            self.clear_preview()
            return None
        try:
            with Image.open(path) as source:
                image = source.convert('RGB')
                image.thumbnail((270, 180), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(image, master=self)
            # Keep both the old and new image alive until Tk switches references.
            self.configure(image=photo, text='')
            self._photo = photo
            return None
        except (OSError, ValueError, tk.TclError) as exc:
            self.clear_preview('Preview could not be opened')
            return f'{type(exc).__name__}: {exc}'


def open_preview_window(master, path):
    """Display a saved render without running Blender; keep image owned by window."""
    path = Path(path)
    with Image.open(path) as source:
        image = source.convert('RGB')
    original_size = image.size
    image.thumbnail((max(120, master.winfo_screenwidth()-100),
                     max(120, master.winfo_screenheight()-180)), Image.Resampling.LANCZOS)
    win = tk.Toplevel(master)
    try:
        win.title('Asset preview — ' + path.parent.name)
        win.configure(bg='#111923')
        win.transient(master)
        photo = ImageTk.PhotoImage(image, master=win)
        label = tk.Label(win, image=photo, bg='#111923', borderwidth=0)
        label.pack(padx=12, pady=(12, 4))
        win._preview_photo = photo
        tk.Label(win, text=f'{original_size[0]} × {original_size[1]} px · {path.parent.name}',
                 bg='#111923', fg='#9CAFC0').pack(pady=(0, 10))
        tk.Button(win, text='Close', command=win.destroy, padx=16).pack(pady=(0, 12))
        win.bind('<Escape>', lambda event: win.destroy())
        return win
    except Exception:
        win.destroy()
        raise
