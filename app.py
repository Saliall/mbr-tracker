import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import threading,queue,sys,json
import store
import database_manager as databases
import database_dialog
VERSION='0.1.0-alpha.2.1'

class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('MBR Rush Tracker '+VERSION); self.geometry('1100x740'); self.minsize(820,570)
        path=database_dialog.initialize(self); self.q=queue.Queue(); self.status=tk.StringVar(value='Local database: '+path); self.busy=False; self.checking=False
        top=ttk.Frame(self,padding=10); top.pack(fill='x'); self.imp=ttk.Button(top,text='Import PokerCraft TXT / ZIP',command=self.start); self.imp.pack(side='left')
        ttk.Button(top,text='Check for update',command=self.update_check).pack(side='left',padx=8)
        ttk.Button(top,text='Databases',command=lambda: None if self.busy else database_dialog.Dialog(self)).pack(side='left')
        self.vars={k:tk.StringVar() for k in ('position','min_bb','max_bb','buyin','level','date_from','date_to')}; f=ttk.Frame(self,padding=8); f.pack(fill='x')
        for i,(k,label) in enumerate(zip(self.vars,('Position','Min eff. BB','Max eff. BB (excl.)','Buy-in','Level','From YYYY/MM/DD','To (exclusive)'))):
            ttk.Label(f,text=label).grid(row=0,column=i,sticky='w'); v=self.vars[k]
            widget=ttk.Combobox(f,textvariable=v,values=('', 'UTG','CO','BTN','SB','BB'),width=8,state='readonly') if k=='position' else ttk.Entry(f,textvariable=v,width=13)
            widget.grid(row=1,column=i,padx=3,sticky='ew'); f.columnconfigure(i,weight=1)
        ttk.Button(f,text='Apply',command=self.refresh).grid(row=1,column=7,padx=5)
        self.summary=tk.StringVar(); ttk.Label(self,textvariable=self.summary,font=('Segoe UI',15,'bold'),padding=10).pack(fill='x')
        self.canvas=tk.Canvas(self,height=180,bg='#ffffff',highlightthickness=0); self.canvas.pack(fill='x',padx=10); self.points=[]; self.canvas.bind('<Configure>',lambda _:self.draw())
        tabs=ttk.Notebook(self); tabs.pack(fill='both',expand=True,padx=10,pady=8)
        self.st=self.table(tabs,'Statistics',('Stat','Value','Hits','Opportunities'))
        self.ht=self.table(tabs,'Hands (latest 1,000)',('ID','Date','Position','Eff BB','Chips','EV chips','EV status')); self.ht.bind('<Double-1>',self.open_hand)
        ttk.Label(self,textvariable=self.status,padding=6).pack(fill='x'); self.after(150,self.poll)
        if store.needs_reanalysis(self.conn): self.start_reanalysis()
        else: self.refresh()
        if getattr(sys,'frozen',False):self.after(1500,lambda:self.update_check(silent=True))
    def table(self,tabs,title,columns):
        f=ttk.Frame(tabs); tabs.add(f,text=title); t=ttk.Treeview(f,columns=columns,show='headings'); s=ttk.Scrollbar(f,command=t.yview); t.configure(yscrollcommand=s.set)
        for x in columns: t.heading(x,text=x); t.column(x,width=125,anchor='center')
        s.pack(side='right',fill='y'); t.pack(fill='both',expand=True); return t
    def filters(self):
        f={k:v.get().strip() for k,v in self.vars.items()};
        for k in ('min_bb','max_bb','level'): f[k]=float(f[k]) if f[k] else None
        return f
    def refresh(self):
        if store.needs_reanalysis(self.conn): return
        try: f=self.filters(); r,stats=store.report(self.conn,**f)
        except Exception as e: messagebox.showerror('Filters',str(e)); return
        ev = "—" if r['ev'] is None else f"{r['ev']:+,.1f}"
        rate = "—" if r['evbb100'] is None else f"{r['evbb100']:+.2f}"
        self.summary.set(f"Hands {r['n']:,}    Chips {r['chips']:+,}    EV {ev}    BB/100 {r['bb100']:+.2f}    EV BB/100 {rate}")
        for t in (self.st,self.ht): t.delete(*t.get_children())
        for s in stats: self.st.insert('', 'end',values=(s['stat'],f"{100*s['hits']/s['opps']:.2f}%",s['hits'],s['opps']))
        for h in store.list_hands(self.conn,**f): self.ht.insert('','end',values=(h[0],h[1],h[2],f'{h[3]:.1f}',h[4],f'{h[5]:.1f}' if h[5] is not None else '—',h[6]))
        self.points=store.graph(self.conn,total=r['n'],**f); self.draw()
    def draw(self):
        c=self.canvas;c.delete('all'); w=max(c.winfo_width(),100);h=max(c.winfo_height(),100);lo=min(0,min((v for p in self.points for v in p if v is not None),default=0));hi=max(0,max((v for p in self.points for v in p if v is not None),default=0)); span=max(hi-lo,1)
        y=lambda n: h-20-(n-lo)/span*(h-45); x=lambda i: 18+i/max(1,len(self.points)-1)*(w-36)
        c.create_line(18,y(0),w-18,y(0),fill='#b5b5b5'); c.create_text(20,12,text='Cumulative BB: actual (blue) / all-in adjusted (orange) — EV alpha',anchor='w',fill='#333333')
        for j,color in ((0,'#2563eb'),(1,'#e07713')):
            if any(p[j] is None for p in self.points): continue
            xy=[v for i,p in enumerate(self.points) for v in (x(i),y(p[j]))]
            if len(xy)>2:c.create_line(*xy,fill=color,width=2)
    def start_reanalysis(self):
        self.busy=True; self.imp.configure(state='disabled'); self.status.set('Recalculating existing hands for the new version; original histories are preserved...')
        def work():
            try:
                with databases.session() as manager:
                    manager.connect(progress=lambda n:self.q.put(('progress',n))).close()
                self.q.put(('reanalysis_done',None))
            except Exception as e:self.q.put(('reanalysis_error',str(e)))
        threading.Thread(target=work,daemon=True).start()
    def start(self):
        if self.busy:return
        if store.needs_reanalysis(self.conn): self.start_reanalysis(); return
        paths=filedialog.askopenfilenames(filetypes=[('PokerCraft','*.txt *.zip'),('All files','*.*')]);
        if not paths:return
        self.busy=True; self.imp.configure(state='disabled');self.status.set('Importing and calculating exact equity...')
        def work():
            try:
                with databases.session() as manager:
                    c=manager.connect()
                    try:r=store.import_paths(c,paths,lambda n:self.q.put(('progress',n)))
                    finally:c.close()
                self.q.put(('done',r))
            except Exception as e:self.q.put(('error',str(e)))
        threading.Thread(target=work,daemon=True).start()
    def poll(self):
        try:
            while True:
                typ,v=self.q.get_nowait()
                if typ=='progress': self.status.set(str(v))
                elif typ=='reanalysis_done':
                    self.busy=False;self.imp.configure(state='normal');self.status.set('Existing hands recalculated.');self.refresh()
                    if getattr(sys,'frozen',False): self.update_check(silent=True)
                elif typ=='reanalysis_error':
                    self.busy=False;self.imp.configure(state='normal');self.status.set('Recalculation failed. Press Import to retry.');messagebox.showerror('Recalculation',v)
                elif typ=='done':
                    self.busy=False;self.imp.configure(state='normal');counts,errors=v;self.status.set(str(counts));self.refresh()
                    if errors:
                        p=store.db_path().with_name('import_errors.txt');p.write_text('\n'.join(errors),encoding='utf-8');messagebox.showwarning('Import',str(counts)+'\nErrors: '+str(p))
                elif typ=='error':self.busy=False;self.imp.configure(state='normal');messagebox.showerror('Import',v)
                elif typ=='update':
                    self.checking=False; v,silent=v
                    if self.busy:continue
                    if v and messagebox.askyesno('Update','Install '+v['tag_name']+'? Local database will be preserved.'):
                        import updater
                        self.status.set('Downloading update...');self.update_idletasks()
                        try:
                            updater.install(v); self.conn.close(); self.destroy(); return
                        except Exception as e:messagebox.showerror('Update',str(e))
                    elif not v and not silent:messagebox.showinfo('Update','No newer release found.')
                elif typ=='update_error':
                    self.checking=False; error,silent=v
                    if not silent:messagebox.showerror('Update',error)
        except queue.Empty:pass
        self.after(150,self.poll)
    def open_hand(self,_):
        sel=self.ht.selection()
        if not sel:return
        ident=self.ht.item(sel[0])['values'][0]; row=self.conn.execute('SELECT raw,actions FROM hands WHERE id=?',(ident,)).fetchone()
        win=tk.Toplevel(self);win.title(ident);win.geometry('800x650'); t=tk.Text(win,wrap='none'); t.pack(fill='both',expand=True);t.insert('1.0',row[0]);t.configure(state='disabled')
        actions=json.loads(row[1]); idx=tk.IntVar(value=0); msg=tk.StringVar()
        def step(v=0):
            i=max(0,min(len(actions)-1,idx.get()+v));idx.set(i);a=actions[i];msg.set(f'{i+1}/{len(actions)} | {a[0]} | {a[1]} | {a[2]} | {a[3]}')
        ttk.Label(win,textvariable=msg).pack();ttk.Button(win,text='Previous action',command=lambda:step(-1)).pack(side='left');ttk.Button(win,text='Next action',command=lambda:step(1)).pack(side='left');step()
    def update_check(self,silent=False):
        if self.busy or self.checking:return
        self.checking=True
        def work():
            try:
                import updater;self.q.put(('update',(updater.check(VERSION),silent)))
            except Exception as e:self.q.put(('update_error',(str(e),silent)))
        threading.Thread(target=work,daemon=True).start()
if __name__=='__main__':App().mainloop()
