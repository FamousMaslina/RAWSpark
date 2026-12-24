"""Minimal Windows / Tk interface to RAWSpark."""
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from rs import DEFAULT, MODES, SOFTWARE, convert, extract


class Window:
    def __init__(self, root):
        root.title(SOFTWARE)
        self.source = tk.StringVar()
        self.destination = tk.StringVar()
        self.mode = tk.StringVar(value=DEFAULT)
        self.bayer = tk.BooleanVar(value=False)
        self.embed = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value='Choose a C-720UZ .RAW or a C-2 / D-230 .BIN file.')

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
        names = ('Grayscale', 'Natural Color', 'Both · Grayscale and Natural Color', 'Native CMYG · Experimental',
                 'Olympus Color · Calibrated RGB', 'All four DNGs')
        choices = ttk.Combobox(frame, values=names, state='readonly')
        choices.current(MODES.index(DEFAULT))
        choices.grid(row=2, column=1, sticky='ew', padx=8, pady=10)
        ttk.Checkbutton(frame, text='Embed the original RAW or BIN in each DNG', variable=self.embed).grid(
            row=3, column=0, columnspan=2, sticky='w')
        bayer = ttk.Checkbutton(frame, text='Add experimental Bayer copies of linear files',
                                variable=self.bayer)
        bayer.grid(row=4, column=0, columnspan=2, sticky='w')

        def select_mode(event):
            mode = MODES[choices.current()]
            self.mode.set(mode)
            if mode == 'cmyg':
                self.bayer.set(False)
            bayer.state(['disabled'] if mode == 'cmyg' else ['!disabled'])
            self.status.set({
                'cmyg': 'Avoid Native CMYG in darktable 5.6.2. Use a linear mode for darktable or RawTherapee.',
                'calibrated': 'Experimental C-2 JPEG match with a fixed white point. Warm casts are possible.',
                'all': 'Includes Native CMYG. Avoid opening the CMYG file in darktable 5.6.2.',
                'color': 'The original RAWSpark color rendering with automatic white balance.',
                'grayscale': 'A single luminance channel reconstructed from all four sensor filters.',
            }.get(mode, 'Both saves grayscale and Natural Color.'))

        def source_changed(*_):
            if Path(self.source.get()).suffix.lower() == '.raw':
                choices.configure(values=('C-720UZ · Native Bayer DNG',), state='disabled')
                choices.current(0)
                self.bayer.set(False)
                bayer.state(['disabled'])
                self.status.set('C-720UZ V0.1 · 2016 × 1500 native samples. Colour and white balance are estimates.')
            elif choices.instate(['disabled']):
                choices.configure(values=names, state='readonly')
                choices.current(MODES.index(self.mode.get()))
                select_mode(None)

        self.source.trace_add('write', source_changed)
        choices.bind('<<ComboboxSelected>>', select_mode)
        self.button = ttk.Button(frame, text='Convert', command=self.run)
        self.button.grid(row=2, column=2, sticky='ew')
        ttk.Button(frame, text='Extract original…', command=self.restore).grid(row=3, column=2)
        ttk.Label(frame, textvariable=self.status, wraplength=460).grid(
            row=5, column=0, columnspan=3, sticky='w', pady=(5, 0))
        root.bind('<Return>', lambda e: self.run())

    def browse_source(self):
        path = filedialog.askopenfilename(
            title='Open EXSpark RAW', filetypes=[('EXSpark photos', '*.raw *.RAW *.bin *.BIN'),
                ('C-720UZ', '*.raw *.RAW'), ('C-2 / D-230', '*.bin *.BIN'), ('All files', '*')])
        if path:
            self.source.set(path)
            if not self.destination.get():
                self.destination.set(str(Path(path).parent))

    def browse_output(self):
        folder = filedialog.askdirectory(title='Choose output folder')
        if folder:
            self.destination.set(folder)

    def restore(self):
        path = filedialog.askopenfilename(title='Extract original from RAWSpark DNG',
                                          filetypes=[('DNG', '*.dng *.DNG')])
        if path:
            output = Path(self.destination.get()) if self.destination.get() else Path(path).parent
            try:
                saved, = extract(Path(path), output)
                self.status.set(f'Restored {saved}')
            except (OSError, ValueError) as error:
                self.status.set(str(error))

    def run(self):
        if not self.source.get().strip():
            self.status.set('Choose a C-720UZ .RAW or a C-2 / D-230 .BIN file first.')
            return
        source = Path(self.source.get())
        output = Path(self.destination.get()) if self.destination.get() else source.parent
        self.destination.set(str(output))
        self.button.state(['disabled'])
        self.status.set('Converting…')
        self.button.update_idletasks()
        try:
            mode = None if source.suffix.lower() == '.raw' else self.mode.get()
            files = convert(source, output, mode,
                            bayer_copy=self.bayer.get(), embed_original=self.embed.get())
            message = 'Saved ' + ', '.join(path.name for path in files)
            if mode in ('cmyg', 'all'):
                message += '\nAvoid opening the CMYG file in darktable 5.6.2.'
            self.status.set(message)
        except (OSError, ValueError) as error:
            self.status.set(str(error))
        finally:
            self.button.state(['!disabled'])


if __name__ == '__main__':
    app = tk.Tk()
    Window(app)
    app.mainloop()
