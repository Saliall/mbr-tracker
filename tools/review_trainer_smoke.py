"""Reproduce trainer/history race and an obsolete fold mapping with synthetic Qt data.

No rendering mocks. Run: python tools/review_trainer_smoke.py [race|fold|sizes|feedback]
"""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def seed():
    from strategy_lab import blank, command, model, UNIT
    import store
    db = store.db_path().parent / "strategy-library.sqlite3"

    def run(action, **p):
        return command(db, dict(action=action, **p))

    doc = blank()
    doc["combos"] = {model()["AA"][0]: {"call": UNIT}}
    if sys.argv[1:] == ["feedback"]:
        # Only one eligible physical combination: deterministic cards & mix, genuine RNG draw.
        doc["combos"] = {model()["AKs"][2]: {"fold": 20_000_000, "call": 50_000_000, "raise": 30_000_000}}
    if sys.argv[1:] == ["sizes"]:
        doc["context"] = dict(sizes="Open 2.5 BB")
    if sys.argv[1:] == ["fold"]:
        doc["combos"][model()["KK"][0]] = {"fold": UNIT}
    rid = run("range_save", name="Live spot", text=json.dumps(doc))["created"]
    old = "previous-spot"
    run("study_finish", name="Past session", data=dict(
        spots={old: dict(name="Other spot", actions=doc["actions"], context={})},
        answers=[dict(id=old, combo=model()["KK"][0], hand="KK",
                      mix={"raise": UNIT}, roll=0, choice="fold")]))
    # A formerly valid mapping lost its target after action deletion.
    doc["actions"].append(dict(id="oldfold", name="Custom muck", color="#507090"))
    run("text_update", id=rid, text=json.dumps(doc))
    run("study_set", name="Previously valid drill", config=dict(
        weights={rid: 1}, folds={rid: "oldfold"}, hands=[], count=1, rng=True, skipFolds=True))
    doc["actions"].pop()
    run("text_update", id=rid, text=json.dumps(doc))


class Gate:
    language = "en"

    def __init__(self):
        self.strategy_replies = 0

    def response(self, kind, *_):
        if kind == "strategy_lab":
            self.strategy_replies += 1
    def serialize(self, *_): pass

    def start(self, app, window, page, *_):
        from PySide6.QtCore import QEventLoop, QTimer
        from PySide6.QtTest import QTest

        def js(code):
            result = []
            loop = QEventLoop()
            def done(value):
                result.append(value)
                loop.quit()
            page.runJavaScript("JSON.stringify(("+code+"))", done)
            if not result:
                QTimer.singleShot(5000, loop.quit)
                loop.exec()
            return json.loads(result[0]) if result and result[0] else None

        def wait(expr):
            end = time.monotonic() + 8
            while time.monotonic() < end:
                if js(expr):
                    return
                QTest.qWait(20)
            raise AssertionError(expr)

        def click(selector):
            q = "document.querySelector("+json.dumps(selector)+")"
            wait(q+" && !"+q+".disabled")
            js(q+".click()")

        def check():
            try:
                click('[data-workspace="Trainer"]')
                if sys.argv[1:] == ["fold"]:
                    click(".ut-sets button")
                    wait("document.querySelector('.ut-weight small') !== null")
                    assert js("document.querySelector('.ut-start').disabled"), "invalid fold mapping silently accepted"
                    wait("document.querySelector('.ut-weight select').value === 'oldfold'")
                    js("""(()=>{const e=document.querySelector('.ut-weight select');e.value='';
                    e.dispatchEvent(new Event('change',{bubbles:true}));return true})()""")
                    click(".ut-start")
                    wait("document.querySelector('.ut-play h2')?.textContent === 'Live spot'")
                elif sys.argv[1:] == ["feedback"]:
                    click(".ut-pick input")
                    click(".ut-use-rng")
                    click(".ut-start")
                    wait("!!document.querySelector('.ut-play .ut-rng')")
                    assert not js("document.querySelector('.ut-choices small') !== null"), "answers leaked before choice"
                    roll = js("document.querySelector('.ut-rng').title")
                    cards = js("document.querySelector('.ut-hole').textContent")
                    # All-in has zero weight. Independent expected bands and conditional frequencies
                    # stay in action order, including a zero-width action without a fourth rectangle.
                    click('[data-answer="allin"]')
                    wait("document.querySelector('.ut-reference')?.dataset.allowed === 'false'")
                    assert js("[...document.querySelectorAll('.ut-ruler .mx-fill > span')].map(e=>parseFloat(e.style.width))") == [20, 50, 30]
                    assert js("[...document.querySelectorAll('.ut-choices small')].map(e=>e.textContent.split(' · ')[0])") == ["20%", "50%", "30%", "0%"]
                    assert js("document.querySelector('.ut-choices [data-answer=call] small').textContent.includes('[20, 70)')")
                    click(".ut-back")
                    wait("document.querySelector('.ut-result-wrap')?.inert===false")
                    assert js("[...document.querySelectorAll('.ut-results tbody tr')].map(e=>[...e.querySelectorAll('td')].slice(1,3).map(c=>c.textContent))") == [
                        ["0.0%", "20.0%"], ["0.0%", "50.0%"], ["0.0%", "30.0%"], ["100.0%", "0.0%"]]
                    click(".ut-retry")
                    wait("!!document.querySelector('.ut-play .ut-rng')")
                    assert [roll, cards] == js("[document.querySelector('.ut-rng').title, document.querySelector('.ut-hole').textContent]")
                    click(".ut-back")
                    wait("[...document.querySelectorAll('.ut-history button')].some(e=>e.textContent.startsWith('Live spot'))")
                    js("[...document.querySelectorAll('.ut-history button')].find(e=>e.textContent.startsWith('Live spot')).click()")
                    wait("document.querySelector('.ut-results .ut-reference')?.dataset.allowed === 'false'")
                    assert js("document.querySelector('.ut-results .ut-hole').textContent") == cards
                elif sys.argv[1:] == ["sizes"]:
                    click(".ut-pick input")
                    click(".ut-start")
                    wait("document.querySelector('.ut-board')?.textContent.includes('Open 2.5 BB')")
                else:
                    click(".ut-pick input")
                    wait("document.querySelector('.ut-start')?.disabled === false")
                    # Both clicks happen before returning control to Qt WebChannel.
                    # The historic session response arrives AFTER the new round starts.
                    replies_after_setup = self.strategy_replies
                    js("""(()=>{document.querySelector('.ut-history button').click();
                    document.querySelector('.ut-start').click();return true})()""")
                    deadline = time.monotonic() + 8
                    while self.strategy_replies == replies_after_setup and time.monotonic() < deadline:
                        QTest.qWait(20)
                    assert self.strategy_replies > replies_after_setup, "history reply did not reach Qt"
                    QTest.qWait(200)  # deliver the native reply and consume its JS microtasks
                    wait("document.querySelector('.ut-play h2')?.textContent === 'Live spot'")
                    assert js("document.querySelector('.ut-play [data-answer=call]').disabled") is False
                    click("[data-answer=call]")
                    wait("document.querySelector('.ut-reference')?.dataset.allowed === 'true'")
                print("PASS Qt trainer review", *(sys.argv[1:] or ["race"]), flush=True)
                app.exit(0)
            except Exception:
                traceback.print_exc()
                print(js("document.body.innerText.slice(-1200)"), flush=True)
                app.exit(1)
        QTimer.singleShot(300, check)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        os.environ["LOCALAPPDATA"] = work
        import desktop
        seed()
        raise SystemExit(desktop.main(soak=Gate()))
