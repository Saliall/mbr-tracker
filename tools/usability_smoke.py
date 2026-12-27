"""Reproducible Russian native UI checks on synthetic hands and saved ranges."""
import argparse
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.unified_platform_smoke import Gate, archive
from tools.range_lab_smoke import BB, BTN


def seed(path):
    import desktop
    rows = []
    for i in range(80):
        cards = ["Ts Td", "Js Jh", "Ad Kc", "Ac Ks", "7s 7d"][i % 5]
        start = "BTN: raises 20 to 40\nSB: folds\nHero: "
        if i % 4 == 0:
            end, amount, winner = "folds\nUncalled bet (20) returned to BTN", 50, "BTN"
        elif i % 7 == 0:
            end, amount, winner = "raises 80 to 120\nBTN: folds\nUncalled bet (80) returned to Hero", 90, "Hero"
        elif i % 3 == 0:
            end, amount, winner = "calls 20\n*** FLOP *** [2s 3d 5c]\nHero: checks\nBTN: bets 40\nHero: folds\nUncalled bet (40) returned to BTN", 90, "BTN"
        else:
            end, amount, winner = "calls 20\n*** FLOP *** [2s 3d 5c]\nHero: bets 40\nBTN: folds\nUncalled bet (40) returned to Hero", 90, "Hero"
        rows.append(archive(dict.fromkeys(["BTN", "SB", "Hero"], 300), start + end,
                            amount, winner=winner, size=5, hero=f"[{cards}]"))
    for i in range(54):
        cards = "Ts Td" if i < 11 else "Ah Qh" if i < 20 else "Js Jd" if i < 32 else "Ad Kd"
        size = 80 if i < 29 else 25
        play = ("Hero: raises 20 to 40\nSB: folds\nBB: calls 20\n*** FLOP *** [2s 3d 5c]\n"
                f"BB: checks\nHero: bets {size}\nBB: folds\nUncalled bet ({size}) returned to Hero")
        rows.append(archive(dict.fromkeys(["Hero", "SB", "BB"], 300), play, 90, size=5, hero=f"[{cards}]"))
    path.write_text("\n".join(raw.replace("#BR9:", f"#BR{5000+i}:") for i, raw in enumerate(rows)))
    assert desktop.run("import", [path]) == ({"rush": len(rows)}, [])
    for name, text in [("BTN · Open", BTN), ("BB · Call", BB)]:
        desktop.run("range_library", dict(action="range_save", folder="root", name=name, text=text))


class Usability(Gate):
    def exercise(self, js, q, wait, click, write, snap, geometry):
        def select(selector, option):
            write(selector, option, "HTMLSelectElement", "change")

        def cards(seq):
            for c in seq:
                click(f'.rl-quick-cards [aria-label="{c}"]')

        def equity():
            wait(q('.rl-eq-row strong')+"&&!document.querySelector('.rl-equity [role=status]')&&document.querySelector('.rl-equity').dataset.equityPreview!=='true'", timeout=45)
            return js(q('.rl-eq-row strong')+".textContent")

        click('[data-workspace="Player Profile"]')
        select('.study-topics', 'blind')
        select('.popup-tools label:nth-child(3) select', 'BB')
        select('.popup-tools label:nth-child(4) select', 'mid10')
        click('.popup-content tr[data-total=false] td:nth-child(4) button')
        wait(q('.scope-results tbody tr:first-child td'))
        geometry('.scope-results')
        assert js(q('.scope-results tbody tr:first-child td')+'.textContent') == '51'
        assert js(q('.scope-results tbody tr:nth-child(2) td')+'.textContent') == '+51,00'
        assert js(q('.scope-results tbody tr:last-child td')+'.textContent') == '+100,00'
        assert js(q('.scope-results tbody tr:first-child td:last-child')+'.textContent') == '80'
        snap('01-blind-defense')
        click('.popup-inspect-actions button:last-child')
        tt = '[data-holding="TT"]'
        wait(q('.popup-matrix '+tt))
        js(q('.popup-matrix '+tt)+'.focus()')
        snap('02-action-frequency')
        click('.popup-matrix '+tt)
        wait(q('.popup-history .scope-strip'))
        assert '10/16' in js(q('.popup-history .scope-strip')+'.innerText')
        assert '7,00' in js(q('.popup-history .scope-strip')+'.innerText')
        snap('03-call-hands')
        click('.popup-head-actions button:last-child')
        select('.study-topics', 'cbet')
        click('[data-cbet-band="pot"] th')
        wait(q('.cbet-drill .scope-strip'))
        assert '29' in js(q('.scope-strip b')+'.textContent')
        snap('04-cbet')
        click('.cbet-drill .analysis-toolbar button:nth-of-type(2)')
        click('.cbet-drill .analysis-toolbar:nth-child(2) button:last-of-type')
        wait(q('.cbet-drill [data-holding="JJ"][data-frequency="75"]'))
        js(q('.cbet-drill [data-holding="JJ"]')+'.focus()')
        snap('05-size-frequency')
        click('.cbet-drill '+tt)
        wait(q('.cbet-drill .scope-strip b')+'?.textContent.endsWith("11")')
        assert js("document.querySelectorAll('.cbet-drill .history-grid tbody tr').length") == 11
        assert '27,50' in js(q('.cbet-drill .scope-strip')+'.innerText')
        snap('06-size-TT')
        write('.cbet-drill input[type=search]', 'BR5080')
        wait(q('.cbet-drill .scope-strip b')+'?.textContent.endsWith(" 1")')
        assert '+2,50' in js(q('.cbet-drill .scope-strip')+'.innerText')
        click('.cbet-drill .analysis-toolbar button:nth-of-type(2)')
        wait(q('.cbet-drill .stat-matrix'))
        click('.cbet-drill .analysis-toolbar button:first-of-type')
        wait(q('.cbet-drill .scope-strip b')+'?.textContent.endsWith(" 1")')
        write('.cbet-drill input[type=search]', '')
        wait(q('.cbet-drill .scope-strip b')+'?.textContent.endsWith("11")')
        click('.cbet-drill .replay-shortcut')
        wait(q('.hr-events [data-event-kind="bets"]'))
        assert not js(q('.hr-report'))
        click('.hr-events button:last-child')
        click('.hr-events button:first-child')
        click('.hr-streets button:nth-child(2)')
        before = js(q('.hr-controls input')+'.value')
        snap('07-archive')
        click('.hr-lab')
        wait(q('.rl-snapshot-button'))
        assert js("document.querySelectorAll('.rl-boardgroup .rl-card').length") == 3
        click('.rl-back')
        assert js(q('.hr-controls input')+'.value') == before
        click('.floating-replay-title button:last-child')
        wait(q('.cbet-drill .scope-strip b')+'?.textContent.endsWith("11")')
        click('.popup-head-actions button:last-child')
        click('[data-workspace="Range Lab"]')
        cards(['Ks','Qs'])
        wait(q('.rl-quick-load option:nth-child(3)'))
        for label in ('BB', 'BTN'):
            value = js("Array.from(document.querySelectorAll('.rl-quick-load option')).find(x=>x.textContent.startsWith('"+label+"')).value")
            select('.rl-quick-load', value)
            wait(q('.rl-quick-load')+'.value==="'+value+'"')
            equity()
        geometry('.rl-matrix')
        snap('08-preflop')
        cards(['Td','9d','6h'])
        first = equity()
        click('[data-category="made:pair"]')
        click('[data-category="draw:flush_draw"]')
        geometry('.rl-apply-filter')
        snap('09-selection')
        click('.rl-apply-filter')
        second = equity()
        assert first != second
        snap('10-filter')
        # Editing controls are disabled for the continuation range. A shortcut
        # must not undo the underlying source and silently pause the line.
        js("document.querySelector('.rl-toggle-filter').focus()")
        js("document.activeElement.dispatchEvent(new KeyboardEvent('keydown',{code:'KeyZ',key:'z',ctrlKey:true,bubbles:true,cancelable:true}))")
        from PySide6.QtTest import QTest
        QTest.qWait(250)
        assert js("document.querySelector('.rl-workspace').dataset.filtered") == 'true'
        assert equity() == second
        click('.rl-toggle-filter')
        assert equity() == first
        click('.rl-toggle-filter')
        assert equity() == second
        click('.rl-boardgroup .rl-cardstrip > :nth-child(4)')
        click('.rl-deck [aria-label="2s"]')
        equity()
        click('[data-category="made:pair"]')
        click('.rl-apply-filter')
        equity()
        wait("document.querySelectorAll('.rl-rollback').length===2")
        snap('11-turn')
        click('.rl-boardgroup .rl-cardstrip > :nth-child(5)')
        click('.rl-deck [aria-label="4h"]')
        equity()
        click('[data-category="made:pair"]')
        click('.rl-apply-filter')
        equity()
        wait("document.querySelectorAll('.rl-rollback').length===3")
        snap('12-river')
        click('.rl-line .rl-rollback:last-child')
        wait("document.querySelectorAll('.rl-rollback').length===2")
        click('.rl-line .rl-rollback:last-child')
        equity()
        click('.rl-boardgroup .rl-cardstrip > :first-child')
        click('.rl-deck [aria-label="5c"]')
        wait(q('.rl-line span'))
        print('PASS usability', self.size, first, second, flush=True)


if __name__ == '__main__':
    args = argparse.ArgumentParser()
    args.add_argument('--width', type=int, default=1366)
    args.add_argument('--height', type=int, default=768)
    args.add_argument('--screenshots', type=Path)
    opt = args.parse_args()
    with tempfile.TemporaryDirectory() as work:
        os.environ['LOCALAPPDATA'] = work
        import desktop
        seed(Path(work)/'fixture.txt')
        raise SystemExit(desktop.main(soak=Usability(None, opt.screenshots, opt.width, opt.height)))
