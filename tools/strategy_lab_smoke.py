"""Actual native Qt WebEngine, isolated synthetic strategy archive, original PNGs.
Native file dialogs are redirected to a temporary file in this test only."""
import argparse,json,os,sys,time,tempfile,traceback,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
RAISE='TT+,AQs+,AKo,A2s-AJs:50,K9s-KQs:60,Q9s-QJs:40,J9s-JTs:40,T9s:20,98s:20,A9o-AQo:30,KTo-KQo:25,QJo:20,22-99:40'
CALL='A2s-AJs:30,K9s-KQs:20,Q9s-QJs:30,J9s-JTs:30,T9s:50,98s:50,A9o-AQo:25,KTo-KQo:25,QJo:20,22-99:30'
ALLIN='A2s-AJs:20,22-99:30'
class Gate:
 def __init__(self,args,work):self.args=args;self.work=work;self.language=args.language
 def response(self,*args):pass
 def serialize(self,*args):pass
 def start(self,app,window,page,*args):
  from PySide6.QtCore import QEventLoop,QTimer
  from PySide6.QtTest import QTest
  from PySide6.QtWidgets import QFileDialog
  import strategy_lab,store
  window.resize(self.args.width,self.args.height);ru=self.language=='ru'
  backup=self.work/'strategy-backup.json'
  QFileDialog.getSaveFileName=staticmethod(lambda *a,**k:(str(backup),'Strategy (*.json)'))
  QFileDialog.getOpenFileName=staticmethod(lambda *a,**k:(str(backup),'Strategy (*.json)'))
  def tr(e,r):return r if ru else e
  def run(js):
   pending=QEventLoop();vals=[]
   def finish(v):vals.append(v);pending.quit()
   page.runJavaScript("JSON.stringify(("+js+"))",finish)
   if not vals:QTimer.singleShot(5000,pending.quit);pending.exec()
   if not vals:raise TimeoutError('JS')
   return json.loads(vals[0]) if vals[0] else None
  def q(s):return 'document.querySelector('+json.dumps(s)+')'
  def wait(js):
   until=time.monotonic()+25
   while time.monotonic()<until:
    if run("!!("+js+")"):return
    QTest.qWait(50)
   raise AssertionError(js)
  def click(s):
   wait(q(s)+'&&!'+q(s)+'.disabled');assert run(f'(()=>{{{q(s)}.click();return true}})()');QTest.qWait(100)
  def textbtn(s,t):
   target='Array.from(document.querySelectorAll('+json.dumps(s)+')).find(b=>b.textContent.trim()==='+json.dumps(t)+'&&!b.disabled)'
   wait(target);run(f"(()=>{{{target}.click();return true}})()");QTest.qWait(100)
  def write(s,value,tag='HTMLInputElement'):
   wait(q(s));run(f"""(()=>{{const e={q(s)};Object.getOwnPropertyDescriptor({tag}.prototype,'value').set.call(e,{json.dumps(value)});e.dispatchEvent(new Event('input',{{bubbles:true}}));return true}})()""");QTest.qWait(120)
  def select(s,v):
   wait(q(s));run(f"(()=>{{const e={q(s)};e.value={json.dumps(v)};e.dispatchEvent(new Event('change',{{bubbles:true}}));return true}})()");QTest.qWait(100)
  def right(s):
   wait(q(s));run(f"(()=>{{{q(s)}.dispatchEvent(new MouseEvent('contextmenu',{{bubbles:true,cancelable:true}}));return true}})()");QTest.qWait(100)
  def layout():
   assert run("(()=>{const root=document.querySelector('.sl-workspace'),matrix=document.querySelector('.sl-matrix').getBoundingClientRect(),editor=document.querySelector('.sl-editor').getBoundingClientRect(),right=document.querySelector('.sl-actions').getBoundingClientRect();return root.scrollHeight<=root.clientHeight+1&&matrix.width>300&&matrix.height>300&&matrix.bottom<=editor.bottom&&matrix.top>=editor.top&&right.right<=innerWidth+1&&right.bottom<=innerHeight+1})()"),run("Array.from(document.querySelectorAll('.sl-workspace,.sl-matrix,.sl-editor,.sl-actions')).map(e=>[e.className,e.getBoundingClientRect().toJSON()])")
  def snap(n):
   if self.args.screenshots:
    QTest.qWait(300);pix=window.grab();assert pix.save(str(self.args.screenshots/(n+'.png')));print('CAPTURE',n,pix.width(),pix.height(),flush=True)
  def saved():
   wait(q('.sl-save-state')+"?.textContent==="+json.dumps(tr('Saved locally','Сохранено локально')))
  def create(k,n):
   textbtn('.sl-create button',tr('+ Folder','+ Папка') if k=='folder' else tr('+ Strategy','+ Стратегия'));write('.sl-create-form input',n);textbtn('.sl-create-form button',tr('Create','Создать'))
   wait("Array.from(document.querySelectorAll('.sl-tree-node')).some(b=>b.textContent.includes("+json.dumps(n)+"))")
  def entry(n):
   target="Array.from(document.querySelectorAll('.sl-tree-node[data-strategy]')).find(b=>b.textContent.includes("+json.dumps(n)+")&&!b.disabled)"
   wait(target);run(f"(()=>{{{target}.click();return true}})()");wait(q('.sl-current h3')+"?.textContent==="+json.dumps(n));QTest.qWait(100)
  def folder(n):
   target="Array.from(document.querySelectorAll('.sl-tree-node[data-folder]')).find(b=>b.textContent.includes("+json.dumps(n)+"))"
   wait(target);run(f"(()=>{{{target}.click();return true}})()");QTest.qWait(100)
  def action(a):
   textbtn('.sl-action-choice',a)
  def import_action(a,txt,show=False,conflict=False):
   textbtn('.sl-actions-bottom button',tr('Import action range','Импорт диапазона действия'));select('.sl-modal select:first-child',a);write('.sl-modal textarea',txt,'HTMLTextAreaElement')
   textbtn('.sl-modal button',tr('Preview','Предпросмотр'));wait(q('.sl-import-preview'))
   if show:snap('07-import-strategy-1366x768')
   if conflict:
    assert run(q('.sl-import-preview .primary')+'.disabled')
    click('.sl-modal header button');return
   textbtn('.sl-import-preview button',tr('Apply import','Импортировать'));wait("!document.querySelector('.sl-modal')");saved()
  def check():
   try:
    wait(q('[data-workspace="Strategy Lab"]'));click('[data-workspace="Strategy Lab"]');wait(q('.sl-workspace'))
    db=store.db_path().parent/'strategy-library.sqlite3'
    if self.args.resume:
     wait(q('.sl-current h3')+"?.textContent==='BTN Open'");wait("document.querySelectorAll('.sl-matrix button[data-state=full]').length===169")
     assert len(strategy_lab.command(db,{'action':'list'})['ranges'])>=4
     print('PASS Strategy Lab restart',self.language,flush=True);app.exit(0);return
    create('folder','MBR');create('folder','Rush');create('folder','10 BB');create('range','BTN Open');wait("document.querySelectorAll('.sl-matrix button').length===169");saved();layout()
    # Brush gesture + undo/redo (real pointer handlers, no model injection).
    run("(()=>{const a=document.querySelector('.sl-matrix button[aria-label=AA]'),b=document.querySelector('.sl-matrix button[aria-label=AKs]');a.dispatchEvent(new PointerEvent('pointerdown',{button:0,buttons:1,bubbles:true}));b.dispatchEvent(new PointerEvent('pointerover',{button:0,buttons:1,bubbles:true,relatedTarget:a}));window.dispatchEvent(new PointerEvent('pointerup',{button:0,bubbles:true}));return true})()")
    wait(q('.sl-matrix button[aria-label=AA]')+".dataset.state==='full'");saved()
    click('.sl-header-actions button[title="Ctrl+Z"]');wait(q('.sl-matrix button[aria-label=AA]')+".dataset.state==='empty'")
    click('.sl-header-actions button[title="Ctrl+Y"]');wait(q('.sl-matrix button[aria-label=AA]')+".dataset.state==='full'")
    # Explicit import action, conflicting input rejected, real mix.
    import_action('raise',RAISE,show=True);import_action('call',CALL);import_action('allin',ALLIN)
    import_action('call','AA:100',conflict=True)
    action('Fold');textbtn('.sl-foot button',tr('Fill whole matrix','Заполнить всю матрицу'));wait("document.querySelectorAll('.sl-matrix button[data-state=full]').length===169");saved();layout()
    snap('01-editor-archive-1366x768');textbtn('.sl-toolbar button',tr('Select','Выделение'));click('.sl-matrix button[aria-label=AJs]');snap('02-mixed-strategy-1366x768')
    textbtn('.sl-toolbar button',tr('Select','Выделение'));click('.sl-matrix button[aria-label=AKs]')
    for a,v in [('Fold','0'),('Call','30'),('Raise 2 BB','50'),('All-in','20')]:write('.sl-mix input[aria-label='+json.dumps(a+' %')+']',v)
    snap('03-mixed-hand-frequencies-1366x768');textbtn('.sl-mix-total button',tr('Apply mix','Применить микс'));saved()
    right('.sl-matrix button[aria-label=AKs]');wait("document.querySelectorAll('.sl-suit-table tbody tr').length===4")
    write('.sl-suit-table input[aria-label="KhAh Call"]','25');write('.sl-suit-table input[aria-label="KhAh Raise 2 BB"]','55')
    snap('04-suit-combinations-1366x768');textbtn('.sl-modal button',tr('Apply suit weights','Применить мастевые веса'));saved()
    wait(q('.sl-matrix button[aria-label=AKs]')+".dataset.exception==='true'")
    textbtn('.sl-actions .sl-pane-head button',tr('Configure','Настроить'));textbtn('.sl-modal button',tr('+ Add action','+ Действие'))
    wait("document.querySelectorAll('.sl-action-settings>div').length===5");write('.sl-action-settings>div:last-child input:not([type=color])','Raise 2.5 BB')
    run("(()=>{const e=document.querySelector('.sl-action-settings>div:last-child input:not([type=color])');e.dispatchEvent(new FocusEvent('focusout',{bubbles:true}));return true})()")
    wait("Array.from(document.querySelectorAll('.sl-action-settings>div input:not([type=color])')).some(e=>e.value==='Raise 2.5 BB')")
    write('.sl-action-settings>div:last-child input[type=color]','#8f78cf');wait(q('.sl-action-settings>div:last-child input[type=color]')+".value==='#8f78cf'");snap('05-custom-actions-colors-1366x768');click('.sl-modal header button');saved()
    # Notes and optional situation persisted.
    textbtn('.sl-current+button',tr('Notes / context','Заметки / контекст'));write('.sl-modal textarea','Training example, not GTO','HTMLTextAreaElement');click('.sl-modal header button');saved()
    # Duplicate strategy via context, modify only clone.
    right('.sl-tree-node[data-strategy][aria-pressed=true]');textbtn('.sl-context-menu button',tr('Copy','Копировать'))
    wait(q('.sl-current h3')+"?.textContent==='BTN Open (2)'");textbtn('.sl-toolbar button',tr('Draw','Кисть'));action('All-in');click('.sl-matrix button[aria-label=AA]');saved()
    entries=strategy_lab.command(db,{'action':'list'})['ranges']
    orig=next(r for r in entries if r['name']=='BTN Open');clone=next(r for r in entries if r['name']=='BTN Open (2)')
    a=json.loads(strategy_lab.command(db,{'action':'get','id':orig['id']})['text']);b=json.loads(strategy_lab.command(db,{'action':'get','id':clone['id']})['text'])
    assert a['combos']['KhAh']=={'call':25000000,'raise':55000000,'allin':20000000},a['combos']['KhAh']
    assert a['combos']['AcAd']!=b['combos']['AcAd'];assert b['combos']['AcAd']=={'allin':100000000}
    assert a['notes']=='Training example, not GTO';assert any(x['name']=='Raise 2.5 BB' and x['color'].lower()=='#8f78cf' for x in a['actions'])
    # Add sibling folder and another real saved strategy, navigate deep hierarchy.
    folder('Rush');create('folder','15 BB');create('range','SB Open');entry('BTN Open');saved()
    snap('06-nested-folders-1366x768')
    if self.args.screenshots:
     window.resize(1920,1080);QTest.qWait(350);layout();snap('08-main-1920x1080')
     window.resize(1024,768);QTest.qWait(350);layout();snap('09-main-1024x768')
     window.resize(self.args.width,self.args.height);QTest.qWait(200)
    # Native save/open dialog invocation, actual file operations under temporary profile.
    textbtn('.sl-header-actions button',tr('Archive / files','Архив / файлы'))
    textbtn('.sl-modal button',tr('Back up entire archive','Резервная копия всего архива'))
    until=time.monotonic()+10
    while not backup.exists() and time.monotonic()<until:QTest.qWait(100)
    assert backup.exists()
    data=json.loads(backup.read_text(encoding='utf8'));assert data['format']=='mbr-strategy-library' and len(data['ranges'])==3
    textbtn('.sl-modal button',tr('Import strategy / restore backup','Импорт стратегии / восстановление'));wait("Array.from(document.querySelectorAll('.sl-tree-node')).some(e=>e.textContent.includes('Imported library'))");click('.sl-modal header button')
    assert len(strategy_lab.command(db,{'action':'list'})['ranges'])==6
    # Return to tracker and reopen. Preserve original selected strategy ID for process restart.
    entry('BTN Open');saved();textbtn('.sl-header-actions button',tr('← Tracker','← В трекер'));wait("!document.querySelector('.sl-workspace')")
    print("PASS Strategy Lab",self.language,self.args.width,self.args.height,flush=True);app.exit(0)
   except Exception:
    traceback.print_exc();print(run("document.body.innerText.slice(0,4000)"),flush=True);app.exit(1)
  QTimer.singleShot(500,check)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--width',type=int,default=1366);p.add_argument('--height',type=int,default=768);p.add_argument('--language',choices=['ru','en'],default='ru');p.add_argument('--screenshots',type=Path);p.add_argument('--resume',type=Path);args=p.parse_args()
 if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
 import desktop
 if args.resume:
  os.environ['LOCALAPPDATA']=str(args.resume);raise SystemExit(desktop.main(soak=Gate(args,args.resume)))
 with tempfile.TemporaryDirectory() as work:
  os.environ['LOCALAPPDATA']=work
  from tests.fixtures import walk
  f=Path(work)/'fixture.txt';f.write_text(walk(971),encoding='utf8');assert desktop.run('import',[f])[0]=={'rush':1}
  code=desktop.main(soak=Gate(args,Path(work)))
  if code!=0:raise SystemExit(code)
  raise SystemExit(subprocess.run([sys.executable,__file__,'--resume',work,'--width',str(args.width),'--height',str(args.height),'--language',args.language],check=False).returncode)
