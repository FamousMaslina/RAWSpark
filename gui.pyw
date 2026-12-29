"""Windows interface for batch conversion with RAWSpark."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from rs import DEFAULT, MODES, SOFTWARE, process
import c720uz
import z2

NAMES = ('Grayscale', 'Natural Color', 'Both · Grayscale and Natural Color',
         'Native CMYG · Experimental', 'Olympus Color · Calibrated RGB', 'All four DNGs')


class Window:
    def __init__(self, root):
        self.root = root
        root.title(SOFTWARE)
        self.files = {}
        self.pool = None
        self.closing = False
        self.destination = tk.StringVar()
        self.bayer = tk.BooleanVar()
        self.embed = tk.BooleanVar()
        self.status = tk.StringVar(value='Select DiMAGE Z2 or C-720UZ .RAW files and C-2 .BIN files.')
        self.hint = tk.StringVar()
        self.detail = tk.StringVar()
        frame = ttk.Frame(root, padding=16)
        frame.pack(fill='both', expand=True)
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(1, weight=1)
        bar = ttk.Frame(frame)
        bar.grid(row=0, columnspan=3, sticky='ew', pady=(0, 8))
        self.controls = []

        def button(parent, text, cmd):
            btn = ttk.Button(parent, text=text, command=cmd)
            self.controls.append(btn)
            return btn

        for label, func in [('Add files…', self.browse_source), ('Remove selected', self.remove),
                            ('Clear', self.clear), ('Extract original…', self.restore)]:
            button(bar, label, func).pack(side='left', padx=(0, 6))

        self.table = ttk.Treeview(frame, columns=('file', 'camera', 'result'), show='headings',
                                  selectmode='extended', height=7)
        for key, title, size in [('file', 'Input file', 190), ('camera', 'Camera', 95),
                                 ('result', 'Result', 340)]:
            self.table.heading(key, text=title, anchor='w')
            self.table.column(key, width=size, minwidth=75, stretch=key != 'camera')
        self.table.grid(row=1, columnspan=3, sticky='nsew', padx=(0, 18))
        scroll = ttk.Scrollbar(frame, orient='vertical', command=self.table.yview)
        scroll.grid(row=1, column=2, sticky='nse')
        self.table.configure(yscrollcommand=scroll.set)
        self.table.bind('<<TreeviewSelect>>', self.show_detail)
        ttk.Label(frame, textvariable=self.detail, wraplength=640).grid(
            row=2, columnspan=3, sticky='w', pady=(4, 8))

        ttk.Label(frame, text='Save to').grid(row=3, sticky='w')
        self.folder = ttk.Entry(frame, textvariable=self.destination)
        self.folder.grid(row=3, column=1, sticky='ew', padx=8)
        self.controls.append(self.folder)
        button(frame, 'Browse…', self.browse_output).grid(row=3, column=2, sticky='ew')
        ttk.Label(frame, text='Leave blank to save beside each original. Existing files are never replaced.').grid(
            row=4, column=1, columnspan=2, sticky='w', padx=8, pady=(3, 10))
        ttk.Label(frame, text='C-2 mode').grid(row=5, sticky='w')
        self.mode = ttk.Combobox(frame, values=NAMES, state='readonly')
        self.mode.current(MODES.index(DEFAULT))
        self.mode.grid(row=5, column=1, sticky='ew', padx=8)
        self.mode.bind('<<ComboboxSelected>>', self.options)
        self.extra = ttk.Checkbutton(frame, text='Add experimental Bayer copies of linear C-2 files',
                                     variable=self.bayer)
        self.extra.grid(row=6, columnspan=3, sticky='w', pady=(8, 0))
        embed = ttk.Checkbutton(frame, text='Embed the original RAW or BIN in each DNG', variable=self.embed)
        embed.grid(row=7, columnspan=3, sticky='w')
        self.controls.extend((self.mode, self.extra, embed))
        ttk.Label(frame, textvariable=self.hint, wraplength=640).grid(
            row=8, columnspan=3, sticky='w', pady=6)
        self.progress = ttk.Progressbar(frame)
        self.progress.grid(row=9, columnspan=3, sticky='ew', pady=8)
        ttk.Label(frame, textvariable=self.status, wraplength=440).grid(
            row=10, columnspan=2, sticky='w')
        self.button = button(frame, 'Convert all', self.run)
        self.button.grid(row=10, column=2, sticky='ew')
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.options()

    def browse_source(self):
        chosen = filedialog.askopenfilenames(
            title='Add EXSpark photographs', filetypes=[('EXSpark photos', '*.raw *.RAW *.bin *.BIN'),
                ('DiMAGE Z2 and C-720UZ', '*.raw *.RAW'), ('C-2 / D-230', '*.bin *.BIN')])
        if chosen:
            self.add(map(Path, chosen))

    def add(self, paths):
        known = set(self.files.values())
        for path in paths:
            if path in known:
                continue
            camera = 'C-2'
            if path.suffix.lower() == '.raw':
                try:
                    camera = {z2.SIZE: 'DiMAGE Z2', c720uz.SIZE: 'C-720UZ'}.get(path.stat().st_size, 'RAW')
                except OSError:
                    camera = 'RAW'
            item = self.table.insert('', 'end', values=(path.name, camera, 'Ready'))
            self.files[item] = path
            known.add(path)
        self.changed()

    def remove(self):
        for item in self.table.selection():
            self.table.delete(item)
            del self.files[item]
        self.changed()

    def clear(self):
        self.table.delete(*self.table.get_children())
        self.files.clear()
        self.changed()

    def changed(self):
        self.detail.set('')
        self.progress['value'] = 0
        self.status.set(f'{len(self.files)} files in the queue.')
        self.options()

    def show_detail(self, event=None):
        items = self.table.selection()
        if items and items[0] in self.files:
            item = items[0]
            self.detail.set(f"{self.files[item]}  ·  {self.table.set(item, 'result')}")
        else:
            self.detail.set('')

    def options(self, event=None):
        has_bin = any(f.suffix.lower() == '.bin' for f in self.files.values())
        enabled = has_bin and self.pool is None
        mode = MODES[self.mode.current()]
        self.mode.configure(state='readonly' if enabled else 'disabled')
        if mode == 'cmyg':
            self.bayer.set(False)
        self.extra.state(['!disabled'] if enabled and mode != 'cmyg' else ['disabled'])
        self.button.state(['!disabled'] if self.files and self.pool is None else ['disabled'])
        hint = 'RAW files produce one native Bayer DNG. Z2 exposure tags transfer automatically when present.'
        if has_bin and mode in ('cmyg', 'all'):
            hint += ' Avoid Native CMYG in darktable 5.6.2. It can crash.'
        elif has_bin and mode == 'calibrated':
            hint += ' Olympus Color is experimental and can look warm.'
        self.hint.set(hint)

    def browse_output(self):
        folder = filedialog.askdirectory(title='Choose output folder')
        if folder:
            self.destination.set(folder)

    def restore(self):
        path = filedialog.askopenfilename(title='Extract original from RAWSpark DNG',
                                          filetypes=[('DNG', '*.dng *.DNG')])
        if path:
            try:
                saved, = process(Path(path), self.output(), extract_original=True)
                self.status.set(f'Restored {saved}')
            except (OSError, ValueError) as error:
                self.status.set(str(error))

    def output(self):
        folder = self.destination.get().strip()
        return Path(folder) if folder else None

    def run(self):
        if self.pool is not None or not self.files:
            return
        self.settings = dict(mode=MODES[self.mode.current()], bayer_copy=self.bayer.get(),
                             embed_original=self.embed.get(), mixed=True)
        self.dest = self.output()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.pending = iter(self.files.items())
        self.failed = self.done = 0
        self.progress.configure(value=0, maximum=len(self.files))
        for control in self.controls:
            control.state(['disabled'])
        for item in self.files:
            self.table.set(item, 'result', 'Queued')
        self.next_file()

    def next_file(self):
        job = next(self.pending, None)
        if self.closing or job is None:
            self.pool.shutdown()
            self.pool = None
            if self.closing:
                self.root.destroy()
                return
            for control in self.controls:
                control.state(['!disabled'])
            self.options()
            self.status.set(f'{self.done - self.failed} succeeded, {self.failed} failed. '
                            'Select a row for details.')
            return
        item, source = job
        self.status.set(f'Converting {self.done + 1} of {len(self.files)} · {source.name}')
        self.table.set(item, 'result', 'Converting…')
        self.table.see(item)
        future = self.pool.submit(process, source, self.dest, **self.settings)
        self.root.after(40, self.finish_file, item, future)

    def finish_file(self, item, future):
        if not future.done():
            self.root.after(40, self.finish_file, item, future)
            return
        try:
            result = 'Saved ' + ', '.join(p.name for p in future.result())
        except Exception as error:
            self.failed += 1
            result = f'Failed · {error}'
        self.table.set(item, 'result', result)
        self.show_detail()
        self.done += 1
        self.progress['value'] = self.done
        self.next_file()

    def close(self):
        if self.pool is None:
            self.root.destroy()
        else:
            self.closing = True
            self.status.set('Finishing the current file before closing…')


if __name__ == '__main__':
    app = tk.Tk()
    Window(app)
    app.mainloop()
