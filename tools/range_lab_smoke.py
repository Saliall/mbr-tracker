"""Native Qt WebEngine Range Lab acceptance and original PNG capture.
   Only synthetic ranges/hand history, isolated temporary profile."""
import argparse,json,os,sys,time,tempfile,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

BTN='22+,A2s+,K5s+,Q8s+,J8s+,T8s+,98s,87s,76s,65s,54s,A8o+,KTo+,QTo+,JTo,AsKs:75,AhKh:50'
BB='22-JJ,A2s-AJs,K2s-KQs,Q5s-QJs,J7s-JTs,T7s-T9s,97s,98s,86s,87s,75s,76s,64s,65s,54s,43s,A2o-AJo,K8o-KQo,Q9o-QJo,J9o-JTo,T9o,AQs:50,KQs:75'
SB='22+,A2s+,K9s+,Q9s+,J9s+,T9s,98s,ATo+,KJo+,QJo'
BOARD='Jh 9h 4c'
HAND="""Poker Hand #BR991001: Tournament #991001, Mystery Battle Royale $1 Hold'em No Limit - Level1(10/20(4)) - 2026/12/26 15:00:00
Table '1' 5-max Seat #1 is the button
Seat 1: Hero (500 in chips)
Seat 2: SB (500 in chips)
Seat 3: BB (500 in chips)
Seat 4: UTG (500 in chips)
Seat 5: CO (500 in chips)
Hero: posts the ante 4
SB: posts the ante 4
BB: posts the ante 4
UTG: posts the ante 4
CO: posts the ante 4
SB: posts small blind 10
BB: posts big blind 20
*** HOLE CARDS ***
Dealt to Hero [As Kh]
UTG: folds
CO: folds
Hero: raises 20 to 40
SB: folds
BB: calls 20
*** FLOP *** [Jh 9h 4c]
BB: checks
Hero: bets 30
BB: calls 30
*** TURN *** [Jh 9h 4c] [2d]
BB: checks
Hero: checks
*** RIVER *** [Jh 9h 4c 2d] [7s]
BB: bets 40
Hero: folds
Uncalled bet (40) returned to BB
BB collected 170 from pot
*** SUMMARY ***
Total pot 170 | Rake 0 | Jackpot 0 | Bingo 0 | Fortune 0 | Tax 0
Board [Jh 9h 4c 2d 7s]
"""
class Gate:
    def __init__(self,args):self.args=args;self.language=args.language
    def response(self,*args):pass
    def serialize(self,*args):pass
    def start(self,app,window,page,*args):
        from PySide6.QtCore import QEventLoop,QTimer
        from PySide6.QtTest import QTest
        window.resize(self.args.width,self.args.height)
        ru=self.language=='ru'
        def tr(e,r):return r if ru else e
        def run(js):
            pending=QEventLoop();vals=[]
            def finish(v):vals.append(v);pending.quit()
            page.runJavaScript("JSON.stringify(("+js+"))",finish)
            if not vals:QTimer.singleShot(5000,pending.quit);pending.exec()
            if not vals:raise TimeoutError('JS')
            return json.loads(vals[0]) if vals[0] else None
        def wait(js):
            end=time.monotonic()+25
            while time.monotonic()<end:
                if run("!!("+js+")"):return
                QTest.qWait(50)
            raise AssertionError(js)
        def q(s):return 'document.querySelector('+json.dumps(s)+')'
        def click(s):
            wait(q(s)+'&&!'+q(s)+'.disabled');assert run(f'(()=>{{{q(s)}.click();return true}})()');QTest.qWait(110)
        def right(s):
            wait(q(s));run(f"(()=>{{{q(s)}.dispatchEvent(new MouseEvent('contextmenu',{{bubbles:true,cancelable:true}}));return true}})()");QTest.qWait(100)
        def write(s,value,tag='HTMLInputElement'):
            wait(q(s));assert run(f"""(()=>{{const e={q(s)};Object.getOwnPropertyDescriptor({tag}.prototype,'value').set.call(e,{json.dumps(value)});e.dispatchEvent(new Event('input',{{bubbles:true}}));return true}})()""");QTest.qWait(180)
        def textbtn(selector,text):
            wait("Array.from(document.querySelectorAll("+json.dumps(selector)+")).some(b=>b.textContent.trim()==="+json.dumps(text)+"&&!b.disabled)")
            assert run("(()=>{Array.from(document.querySelectorAll("+json.dumps(selector)+")).find(b=>b.textContent.trim()==="+json.dumps(text)+").click();return true})()");QTest.qWait(120)
        def text_range(text):
            textbtn('.rl-top button',tr('Range text','Текст'));write('.rl-input textarea',text,'HTMLTextAreaElement');click('.rl-text-popup .rl-pop-head button')
        def hot(code,shift=False,mod=True):
            run("(()=>{document.activeElement?.blur();window.dispatchEvent(new KeyboardEvent('keydown',{code:"+json.dumps(code)+",ctrlKey:"+str(mod).lower()+",shiftKey:"+str(shift).lower()+",bubbles:true,cancelable:true}));return true})()");QTest.qWait(150)
        def read_range():
            textbtn('.rl-top button',tr('Range text','Текст'))
            v=run(q('.rl-input textarea')+'.value')
            click('.rl-text-popup .rl-pop-head button');return v
        def tab(i):click(f'.rl-playerbar .rl-player:nth-child({i+1}) button')
        def picker(kind,selection):
            click('.rl-'+('boardgroup' if kind=='board' else 'deadgroup' if kind=='dead' else 'cardgroup')+' .rl-cardstrip')
            wait(q('.rl-picker'));textbtn('.rl-picker .rl-controls button',tr('Clear','Очистить'))
            if kind=='board' and len(selection)>3:
                write('.rl-picker input', ' '.join(selection))
            else:
                for c in selection:click(f'.rl-deck button[aria-label="{c}"]')
            if run(q('.rl-picker')+'!==null'):click('.rl-picker .rl-controls button:last-of-type')
        def eq(n=2):wait(f"document.querySelectorAll('.rl-eq-row strong').length==={n}&&!document.querySelector('.rl-equity [role=status]') && !!document.querySelector('.rl-eq-status .rl-live') && (document.querySelector('.rl-equity').dataset.equityMethod==='exact'||document.querySelector('.rl-equity').dataset.equityIterations==='20000')")
        def layout():
            assert run("(()=>{const root=document.querySelector('.rl-workspace'),matrix=document.querySelector('.rl-matrix').getBoundingClientRect(),editor=document.querySelector('.rl-editor').getBoundingClientRect(),right=document.querySelector('.rl-equity').getBoundingClientRect();return root.scrollHeight<=root.clientHeight+1&&matrix.width>300&&document.querySelector('.rl-header').getBoundingClientRect().height<=49&&getComputedStyle(document.querySelector('.rl-panel-heading h3')).display!=='none'&&matrix.bottom<=editor.bottom&&matrix.top>=editor.top&&right.right<=innerWidth+1&&right.bottom<=innerHeight+1})()"),run("Array.from(document.querySelectorAll('.rl-workspace,.rl-matrix,.rl-editor,.rl-equity')).map(e=>[e.className,e.getBoundingClientRect().toJSON(),e.scrollHeight,e.clientHeight])")
        def snap(n):
            if self.args.screenshots:
                wait("document.querySelector('.rl-totals b')&&document.querySelectorAll('.rl-matrix button[aria-pressed=true]').length>0")
                QTest.qWait(350);pix=window.grab();assert pix.save(str(self.args.screenshots/(n+'.png')));print('CAPTURE',n,pix.width(),pix.height(),flush=True)
        def check():
            try:
                if self.args.transfer_only:
                    # Same frame and five named seats; no choice depends on future outcomes.
                    click('[data-workspace="Hands"]');search='.archive-history input[type=search]'
                    wait("document.querySelectorAll('.history-grid .replay-shortcut').length===3")
                    write(search,'BR99100');wait("document.querySelectorAll('.history-grid .replay-shortcut').length===2")
                    click('.history-grid .replay-shortcut')
                    ids="Array.from(document.querySelectorAll('.ix-list-item'),b=>b.dataset.handId)"
                    wait("document.querySelectorAll('.ix-list-item').length===2")
                    assert set(run(ids))=={'BR991001','BR991002'}
                    click('.hr-streets button:first-child')
                    before=run(q('.hr-controls input[type=range]')+'.value')
                    cursor=q('.ix-list-item[aria-current="true"]')
                    origin=run(cursor+".getAttribute('data-hand-id')")
                    click('.hr-lab')
                    labels="Array.from(document.querySelectorAll('.rl-player>button:first-child'),b=>b.textContent.trim())"
                    original=run(labels)
                    assert len(original)==5,original
                    tab(3);distinct='AKs:29,AsKs:0.000001,AcKc:0';text_range(distinct)
                    click('.rl-player:nth-child(3) .rl-remove');wanted=original[:2]+original[3:]
                    assert run(labels)==wanted
                    click('.rl-back');assert run(q('.hr-controls input[type=range]')+'.value')==before
                    assert run(cursor+".getAttribute('data-hand-id')")==origin
                    click('.hr-lab');actual=run(labels)
                    tab(2);restored=read_range()
                    # Astra's partial fills must display Dot's restored, suit-sensitive
                    # source (not reweighted to the remaining suits or defaulted to 100%).
                    # Hero As Kh blocks spades and hearts. Of the four AKs physical
                    # combinations diamonds contribute 29%, clubs zero, hearts 29%
                    # blocked, spades 0.000001% blocked.
                    ks='.rl-matrix button[aria-label="AKs"] .mx-fill'
                    wait(q(ks+' [data-blocked=true]'))
                    percentages=run("Array.from("+q(ks)+".children,e=>[parseFloat(e.style.width),e.dataset.blocked==='true'])")
                    assert len(percentages)==2 and [v[1] for v in percentages]==[False,True],percentages
                    # CSS may round the subpixel share; exact unit preservation is checked below.
                    assert abs(percentages[0][0]-7.25)<.00001 and abs(percentages[1][0]-7.25000025)<.00001,percentages
                    click('.rl-matrix button[aria-label="22"]')
                    painted=set(read_range().split(','))
                    assert {'KsAs:0.000001','KhAh:29','KdAd:29'}<=painted and not any('KcAc' in x for x in painted),painted
                    click('.rl-history button:first-child');assert read_range()==distinct
                    print('PASS restored AKs: live/blocked widths',percentages,'micropercent preserved on paint and undo',flush=True)
                    click('.rl-snapshot-button');wait(q('.rl-snapshot'))
                    from PySide6.QtCore import Qt
                    QTest.keyClick(window.focusProxy() or window,Qt.Key.Key_Escape)
                    QTest.qWait(250)
                    kept=run("!!document.querySelector('.rl-overlay')&&!document.querySelector('.rl-snapshot')")
                    print('decision return:', actual, 'expected:',wanted,'range:', restored, 'Esc stayed in lab:',kept,flush=True)
                    if run("!!document.querySelector('.rl-overlay')"):click('.rl-back')
                    # Other street must not inherit the edited preflop opponent range.
                    click('.hr-streets button:nth-child(2)');click('.hr-lab');tab(1)
                    assert read_range()=='' and len(run(labels))==2
                    assert run(q('.rl-boardgroup')+".textContent.includes('J♥')")
                    click('.rl-back');click('.ix-list-item:not([aria-current="true"])')
                    click('.hr-streets button:first-child');click('.hr-lab');tab(3)
                    assert read_range()=='' and run(labels)==original
                    click('.rl-back');click('.floating-replay-title button:last-child')
                    assert run(q(search)+'.value')=='BR99100'
                    assert run("document.querySelectorAll('.history-grid .replay-shortcut').length") == 2
                    assert kept and wanted==actual and restored==distinct
                    print('PASS Qt transfer: hand/decision/seat isolation; exact source and Escape',flush=True)
                    app.exit(0);return
                wait(q('[data-workspace="Range Lab"]'));click('[data-workspace="Range Lab"]');wait("document.querySelectorAll('.rl-matrix button').length===169")
                layout()
                # Real card picker: two fixed Hero cards and three flop cards.
                picker("hero",['As','Kh']);picker("board",BOARD.split());tab(1);text_range(BB);eq();layout()
                assert run(q('.rl-cardgroup .rl-cardstrip')+".textContent.includes('A♠')");snap('01-hand-vs-range-1366x768')
                tab(0);text_range('AsKh:75');eq()
                click('.rl-cardgroup .rl-cardstrip .rl-card:nth-child(2)');wait(q('.rl-picker'))
                assert run(q('.rl-deck button[aria-label="Jh"]')+'.disabled')
                click('.rl-deck button[aria-label="Kd"]');wait("!document.querySelector('.rl-picker')")
                assert read_range()=='AsKd:75';hot('KeyZ');assert read_range()=='AsKh:75';hot('KeyZ');assert read_range()=='AsKh';eq()
                # Two real broad ranges.
                tab(0);text_range(BTN);eq();layout();snap('02-range-vs-range-1366x768')
                # Independent exact text histories including physical suit exceptions.
                hot('KeyZ');assert read_range()=='AsKh'
                tab(1);assert read_range()==BB;hot('KeyZ');assert read_range()==''
                hot('KeyY');assert read_range()==BB
                tab(0);hot('KeyZ',True);assert read_range()==BTN;eq()
                # Drag eraser begins on an unselected cell, then crosses a selected cell.
                textbtn('.rl-tools button',tr('Erase','Искл.'))
                run("(()=>{let a=document.querySelector('[aria-label=\"32o\"]'),b=document.querySelector('[aria-label=\"AA\"]');a.dispatchEvent(new PointerEvent('pointerdown',{button:0,buttons:1,bubbles:true}));b.dispatchEvent(new PointerEvent('pointerover',{button:0,buttons:1,bubbles:true}));window.dispatchEvent(new PointerEvent('pointerup'));return true})()")
                QTest.qWait(300);assert not run(q('.rl-matrix [aria-label="AA"]')+".getAttribute('aria-pressed')==='true'")
                hot('KeyZ');assert read_range()==BTN;eq()
                textbtn('.rl-tools button',tr('Paint','Выбор'))
                click('.rl-view button:nth-child(2)');wait(q('.rl-matrix')+".dataset.mode==='equity'");assert run("document.querySelectorAll('.rl-matrix [data-value-state=value]').length>30");snap('03-equity-heatmap-1366x768')
                click('.rl-detail [data-category="made:pair"]');wait(q('.rl-matrix')+".dataset.mode==='category'");assert run("document.querySelectorAll('.rl-matrix [data-highlight=yes]').length>0");snap('04-made-category-1366x768')
                click('.rl-detail [data-category="draw:flush_draw"]');wait(q('.rl-detail [data-category="draw:flush_draw"]')+".getAttribute('aria-pressed')==='true'");snap('05-draw-category-1366x768')
                # Hover previews a different category without replacing pinned one.
                run("(()=>{const e=document.querySelector('[data-category=\"made:pair\"]');e.dispatchEvent(new MouseEvent('mouseover',{bubbles:true}));return true})()");QTest.qWait(100)
                assert run(q('[data-category="draw:flush_draw"]')+".getAttribute('aria-pressed')==='true'")
                run("(()=>{const e=document.querySelector('[data-category=\"made:pair\"]');e.dispatchEvent(new MouseEvent('mouseout',{bubbles:true}));return true})()")
                click('.rl-view button:first-child')
                run("(()=>{document.querySelector('.rl-matrix [aria-label=\"AKs\"]').dispatchEvent(new PointerEvent('pointerover',{bubbles:true}));return true})()");QTest.qWait(150);snap('03-suit-preview-1366x768')
                right('.rl-matrix [aria-label="AKs"]');wait("document.querySelectorAll('.rl-combos input').length===4")
                snap('06-suit-weights-1366x768')
                write('.rl-combos input[aria-label="KhAh weight"],.rl-combos input[aria-label="AhKh weight"]','35')
                run("(()=>{const e=document.querySelector('.rl-combos input[aria-label=\"KhAh weight\"],.rl-combos input[aria-label=\"AhKh weight\"]');e.dispatchEvent(new FocusEvent('focusout',{bubbles:true}));return true})()")
                wait("Array.from(document.querySelectorAll('.rl-combos input')).some(e=>e.value==='35')");click('.rl-inspector .rl-pop-head button');eq();hot('KeyZ');assert read_range()==BTN;hot('KeyY');eq()
                click('.rl-boardgroup .rl-cardstrip .rl-card:nth-child(3)');wait(q('.rl-picker'));snap('07-board-picker-1366x768');click('.rl-deck button[aria-label="5c"]');wait("!document.querySelector('.rl-picker')");assert run(q('.rl-boardgroup')+".textContent.includes('5♣')");picker('board',BOARD.split());eq();click('.rl-boardgroup .rl-cardstrip');wait(q('.rl-picker'))
                click('.rl-deck button[aria-label="2d"]');wait("!document.querySelector('.rl-picker')");eq();assert run(q('.rl-boardgroup')+".textContent.includes("+json.dumps(tr('Turn','Тёрн'))+")")
                picker('board',BOARD.split());eq()
                click('.rl-library>button');wait("Array.from(document.querySelectorAll('.rl-lib-list button')).some(b=>b.textContent.includes('Rush'))")
                run("(()=>{Array.from(document.querySelectorAll('.rl-lib-list button')).find(b=>b.textContent.includes('Rush')).click();return true})()")
                wait("Array.from(document.querySelectorAll('.rl-lib-list button')).some(b=>b.textContent.includes('BTN'))")
                run("(()=>{Array.from(document.querySelectorAll('.rl-lib-list button')).find(b=>b.textContent.includes('BTN · Open')).click();return true})()");wait("Array.from(document.querySelectorAll('.rl-lib-list button')).some(b=>b.textContent.includes('BTN · Open')&&b.getAttribute('aria-pressed')==='true')");snap('08-library-1366x768')
                click('.rl-lib-destination button');eq();wait(q('.rl-totals')+"?.textContent.includes('357.3')")
                write('.rl-lib-search','BB · Call vs BTN');wait("document.querySelectorAll('.rl-load-now').length===1")
                click('.rl-load-now');eq();wait(q('.rl-lib-status')+".textContent.includes('BB · Call vs BTN')")
                write('.rl-lib-search','BTN · Open 20 BB');wait("document.querySelectorAll('.rl-load-now').length===1")
                run("(()=>{const e=document.querySelector('.rl-lib-search');e.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));return true})()");eq()
                wait(q('.rl-lib-status')+".textContent.includes('BTN · Open 20 BB')")
                write('.rl-lib-search','')
                write('.rl-lib-toolbar input','Saved range');wait(q('.rl-lib-toolbar input')+"?.value==='Saved range'");textbtn('.rl-lib-toolbar button',tr('Save range','Сохранить'));wait("Array.from(document.querySelectorAll('.rl-lib-list button')).some(b=>b.textContent.includes('Saved range'))");click('.rl-library>button')
                click('.rl-playerbar > button');text_range(SB);eq(3);tab(1);snap('09-multiway-1366x768')
                click('.rl-playerbar .rl-player:nth-child(3) .rl-remove');eq();tab(0)
                if self.args.screenshots:
                    window.resize(1920,1080);QTest.qWait(350);layout();snap('11-main-1920x1080')
                    window.resize(1024,768);QTest.qWait(350);layout();snap('12-main-1024x768')
                    window.resize(self.args.width,self.args.height);QTest.qWait(250)
                # Independent exact river control from Stage 2.
                tab(0);text_range('AsAd');tab(1);text_range('KsKd:25,AcAh:75');picker('board',['2c','3d','7h','9s','Qc'])
                wait(q('.rl-eq-row strong')+"?.textContent==='62.50%'")
                picker('board',['2c','3d','7h','9s','Kh']);wait(q('.rl-eq-row strong')+"?.textContent==='37.50%'")
                click('.rl-back');click('[data-workspace="Hands"]');click('.history-grid .replay-shortcut');wait(q('.hr-streets'));click('.hr-streets button:nth-child(2)')
                before=run(q('.hr-controls input[type=range]')+".value")
                textbtn('.hr-toolbar button','Range Lab');wait(q('.rl-overlay'))
                assert run(q('.rl-boardgroup')+".textContent.includes('J♥')&&"+q('.rl-cardgroup')+".textContent.includes('A♠')")
                tab(1);text_range(BB);eq();snap('10-from-replayer-1366x768')
                click('.rl-back');wait("!document.querySelector('.rl-overlay')");assert run(q('.hr-controls input[type=range]')+".value==="+json.dumps(before))
                textbtn('.hr-toolbar button','Range Lab');eq();click('.rl-back')
                print("PASS Qt Range Lab",self.language,self.args.width,self.args.height,flush=True);app.exit(0)
            except Exception:
                traceback.print_exc();print(run("document.body.innerText.slice(0,3500)"),flush=True);app.exit(1)
        QTimer.singleShot(500,check)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument('--transfer-only',action='store_true');p.add_argument('--width',type=int,default=1366);p.add_argument('--height',type=int,default=768);p.add_argument('--language',choices=['ru','en'],default='ru');p.add_argument('--screenshots',type=Path);args=p.parse_args()
    if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        os.environ['LOCALAPPDATA']=work
        import desktop,store
        from range_library import command
        f=Path(work)/'fixture.txt';f.write_text(HAND+('\n'+HAND.replace('991001','991002')+'\n'+HAND.replace('991001','831337') if args.transfer_only else ''),encoding='utf-8')
        assert desktop.run('import',[f])[0]=={'rush':3 if args.transfer_only else 1}
        db=store.db_path().parent/'range-library.sqlite3'
        folder=lambda p,n:command(db,{'action':'folder_create','parent':p,'name':n})['created']
        save=lambda p,n,t:command(db,{'action':'range_save','folder':p,'name':n,'text':t})
        m=folder('root','MBR · Rush');fin=folder('root','MBR · Final');a=folder(m,'Префлоп · 10–15 BB');b=folder(m,'Префлоп · 15–25 BB')
        save(m,'BTN · Open 20 BB',BTN);save(m,'BB · Call vs BTN',BB);save(m,'SB · Open 15 BB',SB);save(a,'BTN · Open',BTN);save(b,'BB · Defend',BB);save(fin,'BTN · Open 15 BB',BTN)
        raise SystemExit(desktop.main(soak=Gate(args)))
