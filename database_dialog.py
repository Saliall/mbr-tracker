"""Tk adapter for the same manager as desktop.py."""
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import ttk, simpledialog, filedialog, messagebox

import database_manager as databases
import store


def initialize(app):
    try:
        app.instance = databases.instance_lock()
    except RuntimeError as error:
        messagebox.showwarning('MBR Tracker', str(error))
        raise SystemExit(1) from error
    while True:
        try:
            with databases.session() as manager:
                path = manager.get()['path']
                app.conn = manager.connect(migrate=False)
            return path
        except Exception as error:
            if not messagebox.askretrycancel('Database unavailable', f'{error}\nRetry with Main?'):
                raise SystemExit(1) from error
            try:
                databases.command(dict(action='switch', key=1))
            except Exception as failure:
                messagebox.showerror('Main unavailable', str(failure))
                raise SystemExit(1) from failure


class Dialog(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title('Databases')
        self.transient(app)
        self.grab_set()
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.pending = False
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.selected = [app.ht.item(i)['values'][0] for i in app.ht.selection()]
        columns = ('Database', 'Bytes', 'Rush', 'Final', 'Tournaments', 'From', 'To', 'Schema')
        self.table = ttk.Treeview(self, columns=columns, show='headings', selectmode='browse')
        for col in columns:
            self.table.heading(col, text=col)
            self.table.column(col, width=140 if col in ('Database', 'Bytes') else 96)
        self.table.pack(fill='both', expand=True)
        self.table.bind('<<TreeviewSelect>>', self.details)
        bar = ttk.Frame(self, padding=6)
        bar.pack(fill='x')
        self.text = tk.StringVar()
        ttk.Label(self, textvariable=self.text, wraplength=830).pack(pady=6)
        ttk.Label(self, text='Switch before importing. Copy uses selected Hands rows or entered hand IDs.').pack()
        for action in ('Switch', 'Create', 'Open', 'Rename', 'Remove', 'Backup', 'Restore', 'Hands', 'Tournaments'):
            ttk.Button(bar, text=action, command=lambda a=action.lower(): self.action(a)).pack(side='left')
        self.submit(dict(action='list'))

    def close(self):
        if not self.pending:
            self.pool.shutdown(wait=False)
            self.destroy()

    def details(self, event=None):
        if not self.pending and self.table.selection():
            item = self.files[int(self.table.selection()[0])]
            self.text.set(item['path'] + ' ' + item.get('error', ''))

    def submit(self, data):
        self.pending = True
        self.text.set('Working…')
        job = self.pool.submit(databases.command, data)

        def poll():
            if not job.done():
                self.after(80, poll)
                return
            self.pending = False
            try:
                result = job.result()
                if data['action'] == 'list':
                    self.table.delete(*self.table.get_children())
                    self.files = {item['id']: item for item in result}
                    for f in result:
                        values = [('* ' if f['active'] else '') + f['name']]
                        values.extend(f.get(k, '—') for k in ('size', 'rush', 'final', 'tournaments'))
                        values.extend((f.get(k) or '—')[:10] for k in ('start', 'end'))
                        self.table.insert('', 'end', iid=str(f['id']), values=values + [f.get('version', '—')])
                    self.table.selection_set(str(result[0]['id']))
                else:
                    if isinstance(result, dict):
                        messagebox.showinfo('Copy', str(result), parent=self)
                    self.submit(dict(action='list'))
            except Exception as error:
                self.text.set(str(error))
                messagebox.showerror('Databases', str(error), parent=self)
        poll()

    def action(self, action):
        if self.pending or not self.table.selection():
            return
        key = int(self.table.selection()[0])
        item = self.files[key]
        data = dict(action=action, key=key)
        if action == 'switch':
            return self.switch(key)
        if action in ('create', 'open', 'rename', 'restore', 'remove'):
            prompt = 'Unique display name:'
            if action == 'remove':
                verb = 'Delete file permanently' if item['owned'] else 'Unregister only (keep file)'
                prompt = f"{verb}: {item['path']}\nType {item['name']} to confirm:"
            data['name'] = simpledialog.askstring(action, prompt, parent=self)
            if not data['name']:
                return
        if action in ('open', 'restore', 'backup'):
            choose = filedialog.asksaveasfilename if action == 'backup' else filedialog.askopenfilename
            data['path'] = choose(parent=self, defaultextension='.sqlite3')
            if not data['path']:
                return
        if action in ('hands', 'tournaments'):
            ids = simpledialog.askstring('Copy ' + action, 'From active to ' + item['name'] +
                                         '\nHand IDs (one per tournament is enough):', parent=self,
                                         initialvalue=' '.join(map(str, self.selected)))
            if not ids:
                return
            data.update(action='copy', ids=ids.replace(',', ' ').split(), whole=action == 'tournaments')
        self.submit(data)

    def switch(self, key):
        app = self.app
        conn = None
        try:
            with databases.session() as manager:
                manager.switch(key)
                conn = manager.connect(migrate=False)
                item = manager.get()
        except Exception as error:
            if conn:
                conn.close()
            messagebox.showerror('Switch', str(error), parent=self)
            return
        app.conn.close()
        app.conn = conn
        for child in app.winfo_children():
            if isinstance(child, tk.Toplevel) and child is not self:
                child.destroy()
        for value in app.vars.values():
            value.set('')
        for table in (app.ht, app.st):
            table.delete(*table.get_children())
        app.summary.set('')
        app.points = []
        app.draw()
        app.status.set(item['name'] + ': ' + item['path'])
        self.close()
        if store.needs_reanalysis(conn):
            app.start_reanalysis()
        else:
            app.refresh()
