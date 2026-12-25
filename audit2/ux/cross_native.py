"""Cross-check integrated filter and cash fixes on four invented hands, not a customer's database.
Build the target tree; set QT_QPA_PLATFORM=offscreen if needed. No import of peer oracles."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import sys
import tempfile
import time

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--product",type=Path,default=Path.cwd())
    parser.add_argument("--language",choices=["en","ru"],required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    sys.path.insert(0,str(args.product.resolve()))
    import desktop
    import database_manager
    from explorer import explore
    from hand_replay import load_replay
    from night_stats import detail
    from store import import_paths
    from tests.fixtures import walk,allin
    from tests.test_financial import summary
    from PySide6.QtCore import QEventLoop,QTimer
    results={}
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["LOCALAPPDATA"]=tmp
        base="Dealt to Hero [As Ad]"
        hid=lambda raw:raw.replace("Tournament #1,","Tournament #27,")
        # Other players may be dealt between two Hero messages; repeated As must not make AA.
        text="\n\n".join(map(hid,[
            walk(801).replace(base,"Dealt to Hero [Ad]\nDealt to BTN [9h 8h]\nDealt to Hero [As]"),
            walk(802).replace(base,"Dealt to Hero [As]\nDealt to Hero [As]"),
            allin(803).replace(base,"Dealt to Hero [As]"), # actual SHOW later discloses Ad
            walk(804).replace(base,"Dealt to Hero")+"Dealt to Hero [As Ad]\n",
        ]))
        hand=Path(tmp)/"invented.txt";hand.write_text(text)
        cash=Path(tmp)/"original.txt"
        cash.write_text(summary(27,payout="$1").replace("10th","1st").replace("1st : Hero, $0"," 1st : Hero, $4"))
        with database_manager.session() as db,closing(db.connect()) as c:
            assert not import_paths(c,[hand,cash])[1]
            def member(**p):
                return {r["id"] for r in explore(c,dict(stage="rush",page=True,**p))["rows"]}
            assert member()=={"BR801","BR802","BR803","BR804"}
            assert member(hero_card="As")=={"BR801","BR802","BR803"}
            for p in ({"hero_card":"Ad"},{"research":{"holding":["AA"]}}):
                assert member(**p)=={"BR801"}
            assert detail(c,dict(stage="rush",stat="@sample"))["known_hands"]==1
            cases={}
            for key,pre,post in [(801,{"As","Ad"},{"As","Ad"}),(802,{"As"},{"As"}),(803,{"As"},{"As","Ad"}),(804,set(),set())]:
                frames=load_replay(c,"BR"+str(key))["frames"]
                shown=False
                for f in frames:
                    if f["event"]["kind"]=="show" and f["event"]["player"]=="Hero":shown=True
                    expected=set() if f["street"]=="blinds" else post if shown else pre
                    assert set(f["hero_cards"])==expected and len(f["hero_cards"])==len(expected)
                assert shown==(key==803)
                cases[str(key)]=len(frames)
            results["holdings"]={"pass":True,"proven_groups":4,"checked_frames":sum(cases.values()),"matrix_known":1}
        class Render:
            language=args.language
            def serialize(self,*_):pass
            def response(self,*_):pass
            def start(self,app,window,page,*_):
                window.resize(1600,1000)
                def pause(ms):
                    loop=QEventLoop();QTimer.singleShot(ms,loop.quit);loop.exec()
                def js(expr):
                    answer=[];loop=QEventLoop()
                    def done(v):answer.append(v);loop.quit()
                    page.runJavaScript("JSON.stringify("+expr+")",done)
                    if not answer:QTimer.singleShot(5000,loop.quit);loop.exec()
                    assert answer,"no rendered reply"
                    return json.loads(answer[0]) if answer[0] else None
                def run():
                    try:
                        end=time.monotonic()+35
                        while time.monotonic()<end:
                            if js("!!document.querySelector('.overview-chart .legend button')&&!!document.querySelector('.financial-results tfoot')"):break
                            pause(60)
                        ru=args.language=="ru"
                        metric=js("document.querySelectorAll('.metric')[2]?.title") or ""
                        legend=js("document.querySelectorAll('.overview-chart .legend button')[1]?.title") or ""
                        assert all(("сбросивших" if ru else "folded") in s.lower() and ("ничь" if ru else "ties") in s.lower() for s in (metric,legend)),"missing model qualification"
                        assert ("не оценка стратегии" if ru else "not strategy ev") in legend.lower()
                        results["ev_help"]={"pass":True,"metric_title":True,"legend_title":True,"language":args.language}
                        amounts=js("[...document.querySelectorAll('.financial-results tfoot td')].map(e=>e.textContent)")
                        assert amounts==["0","—","—","—","—","—"],"cash row falsely numeric"
                        assert js("document.querySelector('.finance-roi .value').textContent")=="—"
                        js("document.querySelector('.finance-coverage summary').click()")
                        coverage=js("document.querySelector('.finance-coverage').innerText")
                        assert "0 / 1" in coverage and ("Неполные данные" if ru else "Incomplete data") in coverage
                        results["cash_numbers"]={"pass":True,"known":1,"confirmed":0,"missing_cells":5,"roi_tile_missing":True}
                        advice=js("document.querySelector('.finance-note > span').innerText").lower()
                        assert ("противореч" if ru else "conflict") in advice,"already imported contradictory original; advice only requests original import"
                        results["cash_advice"]={"pass":True,"mentions_missing_or_conflicting_amounts":True}
                    except Exception as e:results["failure"]={"pass":False,"error":str(e) or type(e).__name__}
                    finally:
                        args.output.write_text(json.dumps(results,indent=2)+"\n")
                        app.exit(int("failure" in results))
                QTimer.singleShot(500,run)
        return desktop.main(soak=Render())

if __name__=="__main__":sys.exit(main())
