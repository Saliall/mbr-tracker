"""Independent, transactional range library. Stored separately from poker databases."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import os
from uuid import uuid4

from range_lab import parse

SCHEMA="""
CREATE TABLE IF NOT EXISTS folders(id TEXT PRIMARY KEY,parent TEXT REFERENCES folders(id) ON DELETE CASCADE,name TEXT NOT NULL,UNIQUE(parent,name));
CREATE TABLE IF NOT EXISTS ranges(id TEXT PRIMARY KEY,folder TEXT NOT NULL REFERENCES folders(id) ON DELETE CASCADE,name TEXT NOT NULL,text TEXT NOT NULL,UNIQUE(folder,name));
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);
INSERT OR IGNORE INTO folders VALUES('root',NULL,'Root');
"""
LIMIT=25*1024*1024

def name(value):
    if not isinstance(value,str) or not value.strip() or len(value.strip())>100 or '\x00' in value:raise ValueError('Invalid library name')
    return value.strip()

def range_text(value):
    if not isinstance(value,str):raise ValueError('Range is invalid')
    parse(value)
    return value  # retain source representation, not a rescaled/rounded serialization

def one(c,sql,args):
    v=c.execute(sql,args).fetchone()
    if v is None:raise ValueError('Library item not found')
    return dict(v)

def folder(c,id):
    return one(c,'SELECT * FROM folders WHERE id=?',(id,))

def folder_depth(c,id):
    depth=0;seen=set()
    while id!='root':
        if id in seen:raise ValueError('Invalid folder graph')
        seen.add(id);id=folder(c,id)['parent'];depth+=1
    return depth

def subtree_height(c,id):
    rows=[dict(r) for r in c.execute('SELECT id,parent FROM folders')]
    children={}
    for r in rows:children.setdefault(r['parent'],[]).append(r['id'])
    pending=[(id,0)];height=0
    while pending:
        node,dep=pending.pop();height=max(height,dep);pending.extend((x,dep+1) for x in children.get(node,[]))
    return height

def unique(c,table,parent,n):
    column='parent' if table=='folders' else 'folder'
    base=n; i=2
    while c.execute(f'SELECT 1 FROM {table} WHERE {column}=? AND name=?',(parent,n)).fetchone():
        suffix=f' ({i})'; n=base[:100-len(suffix)]+suffix;i+=1
    return n

def make_folder(c,parent,n):
    folder(c,parent);id=uuid4().hex;c.execute('INSERT INTO folders VALUES(?,?,?)',(id,parent,unique(c,'folders',parent,name(n))));return id

def make_range(c,parent,n,text,validator=range_text):
    folder(c,parent);id=uuid4().hex;c.execute('INSERT INTO ranges VALUES(?,?,?,?)',(id,parent,unique(c,'ranges',parent,name(n)),validator(text)));return id

def listing(c,created=None):
    data=dict(folders=[dict(r) for r in c.execute("SELECT id,parent,name FROM folders ORDER BY name,id")],
              ranges=[dict(r) for r in c.execute("SELECT id,folder,name FROM ranges ORDER BY name,id")])
    if created:data['created']=created
    return data

def export_atomic(path,payload):
    raw=json.dumps(payload,ensure_ascii=False,indent=2).encode('utf-8')
    path=Path(path); temp=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
            temp=Path(f.name);f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        if temp is not None:temp.unlink(missing_ok=True)

def import_payload(c,data,parent,validator=range_text,format_id="mbr-range",max_depth=None):
    folder(c,parent)
    if not isinstance(data,dict) or data.get('version')!=1:raise ValueError('Unsupported library file')
    if data.get('format')==format_id:
        return make_range(c,parent,data.get('name'),data.get('text'),validator)
    if data.get('format')!=format_id+'-library':raise ValueError('Unsupported library file')
    fs=data.get('folders');rs=data.get('ranges')
    if not isinstance(fs,list) or not isinstance(rs,list) or len(fs)+len(rs)>10000:raise ValueError('Invalid library file')
    # Validate the complete graph, range text and references before mutating.
    nodes={}
    for f in fs:
        if not isinstance(f,dict) or not isinstance(f.get('id'),str) or not isinstance(f.get('parent'),str) or f['id']=='root' or f['id'] in nodes:raise ValueError('Invalid folder graph')
        nodes[f['id']]=f;name(f.get('name'))
    for f in fs:
        seen=set();cur=f
        while cur['id']!='root':
            if cur['id'] in seen or len(seen)>=64:raise ValueError('Invalid folder graph')
            seen.add(cur['id']);pid=cur['parent']
            if pid=='root':break
            if pid not in nodes:raise ValueError('Invalid folder graph')
            cur=nodes[pid]
    range_ids=set()
    for r in rs:
        if not isinstance(r,dict) or not isinstance(r.get('folder'),str) or not isinstance(r.get('id'),str) or r['id'] in range_ids or r['folder'] not in {'root',*nodes}:raise ValueError('Invalid range reference')
        range_ids.add(r['id']);name(r.get('name'));validator(r.get('text'))
    # Strategy backup restored into a fresh root preserves the exact tree.
    empty_root=format_id=='mbr-strategy' and parent=='root' and not c.execute("SELECT 1 FROM folders WHERE id!='root' UNION ALL SELECT 1 FROM ranges LIMIT 1").fetchone()
    if max_depth is not None:
        depth=folder_depth(c,parent)+(0 if empty_root else 1)
        for f in fs:
            cur=f;extra=1
            while cur['parent']!='root':
                extra+=1;cur=nodes[cur['parent']]
            if depth+extra>max_depth:raise ValueError('Folder nesting limit exceeded')
        if depth>max_depth:raise ValueError('Folder nesting limit exceeded')
    root=parent if empty_root else make_folder(c,parent,'Imported library');mapped={'root':root}
    pending=list(fs)
    while pending:
        for f in pending[:]:
            if f['parent'] in mapped:
                mapped[f['id']]=make_folder(c,mapped[f['parent']],f['name']);pending.remove(f)
    for r in rs:make_range(c,mapped[r['folder']],r['name'],r['text'],validator)
    return root

def prepare_archive(c):
    # All tables and the root become visible in one commit; a reader must not
    # run INSERT OR IGNORE or reserve a write lock on an initialized archive.
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='meta'").fetchone() or not c.execute(
            "SELECT 1 FROM folders WHERE id='root'").fetchone():
        c.executescript('BEGIN IMMEDIATE;' + SCHEMA + 'COMMIT;')

def command(db,payload,*,validator=range_text,format_id="mbr-range",allow_txt=True,max_bytes=LIMIT,max_depth=None):
    db=Path(db);db.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(db)) as c:
        c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');prepare_archive(c)
        try:
            with c:
                action=payload.get('action'); created=None
                read_only = (action in ('get','export_file','export_data') or
                             action == 'list' and not (format_id == 'mbr-range' and isinstance(payload.get('legacy'),dict)))
                c.execute('BEGIN' if read_only else 'BEGIN IMMEDIATE')
                if action=='list':
                    legacy=payload.get('legacy')
                    if format_id=='mbr-range' and isinstance(legacy,dict) and not c.execute("SELECT 1 FROM meta WHERE key='legacy_v1'").fetchone():
                        # Migrate exactly once; malformed legacy entries are not erased on the client.
                        for n,text in legacy.items():make_range(c,'root',n,text)
                        c.execute("INSERT INTO meta VALUES('legacy_v1','1')")
                elif action=='get':return one(c,'SELECT * FROM ranges WHERE id=?',(payload.get('id'),))
                elif action=='folder_create':
                    if max_depth is not None and folder_depth(c,payload.get('parent','root'))>=max_depth:raise ValueError('Folder nesting limit exceeded')
                    created=make_folder(c,payload.get('parent','root'),payload.get('name'))
                elif action=='range_save':
                    rid=payload.get('id')
                    if rid:
                        one(c,'SELECT id FROM ranges WHERE id=?',(rid,))
                        target=payload.get('folder','root');folder(c,target)
                        c.execute('UPDATE ranges SET name=?,folder=?,text=? WHERE id=?',(name(payload.get('name')),target,validator(payload.get('text')),rid))
                        created=rid
                    else:created=make_range(c,payload.get('folder','root'),payload.get('name'),payload.get('text'),validator)
                elif action=='text_update':
                    one(c,'SELECT id FROM ranges WHERE id=?',(payload.get('id'),))
                    c.execute('UPDATE ranges SET text=? WHERE id=?',(validator(payload.get('text')),payload.get('id')))
                elif action in ('rename','copy','delete','move'):
                    kind=payload.get('kind');id=payload.get('id')
                    if kind not in ('range','folder') or id=='root':raise ValueError('Invalid library item')
                    table='ranges' if kind=='range' else 'folders';link='folder' if kind=='range' else 'parent'
                    row=one(c,f'SELECT * FROM {table} WHERE id=?',(id,))
                    if action=='rename':c.execute(f'UPDATE {table} SET name=? WHERE id=?',(name(payload.get('name')),id))
                    elif action=='delete':c.execute(f'DELETE FROM {table} WHERE id=?',(id,))
                    elif action=='move':
                        target=payload.get('parent');cur=folder(c,target)
                        if target==row[link]:return listing(c)
                        while cur['id']!='root':
                            if cur['id']==id and kind=='folder':raise ValueError('Cannot move a folder inside itself')
                            cur=folder(c,cur['parent'])
                        if max_depth is not None and kind=='folder' and folder_depth(c,target)+1+subtree_height(c,id)>max_depth:raise ValueError('Folder nesting limit exceeded')
                        c.execute(f'UPDATE {table} SET {link}=?,name=? WHERE id=?',(target,unique(c,table,target,row['name']),id))
                    elif kind=='range':created=make_range(c,row['folder'],row['name'],row['text'],validator)
                    else:
                        # Snapshot original descendants before inserting copies.
                        all_f=[dict(f) for f in c.execute('SELECT * FROM folders')]
                        all_r=[dict(r) for r in c.execute('SELECT * FROM ranges')]
                        created=make_folder(c,row['parent'],row['name']);mapped={id:created};pending=[id]
                        while pending:
                            parent=pending.pop()
                            for r in all_r:
                                if r['folder']==parent:make_range(c,mapped[parent],r['name'],r['text'],validator)
                            for f in all_f:
                                if f['parent']==parent:
                                    mapped[f['id']]=make_folder(c,mapped[parent],f['name']);pending.append(f['id'])
                elif action in ('export_file','export_data'):
                    if payload.get('id'):
                        r=one(c,'SELECT name,text FROM ranges WHERE id=?',(payload['id'],))
                        data=dict(format=format_id,version=1,**r)
                    else:
                        data=dict(format=format_id+'-library',version=1,folders=[dict(r) for r in c.execute("SELECT * FROM folders WHERE id!='root'")],ranges=[dict(r) for r in c.execute('SELECT * FROM ranges')])
                    if action=='export_data':return data
                    export_atomic(payload['path'],data)
                elif action=='import_data':
                    created=import_payload(c,payload.get('data'),payload.get('parent','root'),validator,format_id,max_depth)
                elif action=='import_file':
                    path=Path(payload['path'])
                    if path.stat().st_size>max_bytes:raise ValueError('Library file too large')
                    raw=path.read_text(encoding='utf-8-sig')
                    if path.suffix.lower()=='.txt' and allow_txt:created=make_range(c,payload.get('parent','root'),path.stem,raw,validator)
                    else:created=import_payload(c,json.loads(raw),payload.get('parent','root'),validator,format_id,max_depth)
                else:raise ValueError('Unknown library action')
                return listing(c,created)
        except sqlite3.IntegrityError as e:raise ValueError('Duplicate name or invalid library operation') from e
