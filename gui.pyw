"""Minimal Windows / Tk interface to RAWSpark."""
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from rs import DEFAULT, MODES, SOFTWARE, convert


class Window:
    def __init__(self, root):
        root.title(SOFTWARE)
        self.source = tk.StringVar()
        self.destination = tk.StringVar()
        self.mode = tk.StringVar(value=DEFAULT)
        self.status = tk.StringVar(value='Choose a local EXSpark RAW capture. Color is experimental.')

        frame = ttk.Frame(root, padding=14)
        frame.pack(fill='both', expand=True)
        frame.columnconfigure(1, weight=1)
        fields = [('RAW file', self.source, self.browse_source),
                  ('Output folder', self.destination, self.browse_output)]
        for row, (label, var, action) in enumerate(fields):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky='w')
            ttk.Entry(frame, textvariable=var, width=48).grid(
                row=row, column=1, padx=8, pady=4, sticky='ew')
            ttk.Button(frame, text='Browse…', command=action).grid(row=row, column=2)
        ttk.Label(frame, text='DNG mode').grid(row=2, column=0, sticky='w')
        choices = ttk.Frame(frame)
        choices.grid(row=2, column=1, sticky='w', padx=8, pady=10)
        for option in MODES:
            ttk.Radiobutton(choices, text=option.title(), variable=self.mode,
                            value=option).pack(side='left', padx=(0, 12))
        self.button = ttk.Button(frame, text='Convert', command=self.run)
        self.button.grid(row=2, column=2)
        ttk.Label(frame, textvariable=self.status, wraplength=460).grid(
            row=3, column=0, columnspan=3, sticky='w', pady=(5, 0))
        root.bind('<Return>', lambda e: self.run())

    def browse_source(self):
        path = filedialog.askopenfilename(
            title='Open EXSpark RAW', filetypes=[('EXSpark RAW', '*.bin *.BIN'), ('All files', '*')])
        if path:
            self.source.set(path)
            if not self.destination.get():
                self.destination.set(str(Path(path).parent))

    def browse_output(self):
        folder = filedialog.askdirectory(title='Choose output folder')
        if folder:
            self.destination.set(folder)

    def run(self):
        if not self.source.get().strip():
            self.status.set('Choose a completed RAW slot BIN file first.')
            return
        source = Path(self.source.get())
        output = Path(self.destination.get()) if self.destination.get() else source.parent
        self.destination.set(str(output))
        self.button.state(['disabled'])
        self.status.set('Converting…')
        self.button.update_idletasks()
        try:
            files = convert(source, output, self.mode.get())
            self.status.set('Saved ' + ' and '.join(path.name for path in files))
        except (OSError, ValueError) as error:
            self.status.set(str(error))
        finally:
            self.button.state(['!disabled'])


if __name__ == '__main__':
    app = tk.Tk()
    Window(app)
    app.mainloop()
