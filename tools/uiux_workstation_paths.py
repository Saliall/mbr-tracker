"""Additional native interactions for the experimental workbench (called by its gate)."""

import json
import re
import sqlite3
from contextlib import closing


def exercise(js, wait, q, click, step, nav, window):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from hand_replay import load_replay
    from night_archive import candidates
    from store import db_path

    def connection():
        db = sqlite3.connect(db_path().resolve().as_uri() + '?mode=ro', uri=True)
        db.row_factory = sqlite3.Row
        return db

    row = '.tracker-hands .archive-history .history-grid tbody tr'
    pos = '.filter-position select'
    stage = '.wb-heading-context .workspace-stages button'
    target = lambda: window.focusProxy() or window

    def checked_ids(stg):
        with closing(connection()) as c:
            wanted = [r[0] for r in c.execute(
                "SELECT h.id FROM hands h JOIN players p ON p.hand_id=h.id "
                "WHERE h.stage=? AND p.name='Hero' AND p.position='BTN' "
                "ORDER BY h.played DESC,h.id LIMIT 100", [stg])]
        assert wanted, 'Fixture must contain selected hands'
        # Check the precise source order and membership, not just row counts.
        wait("JSON.stringify([...document.querySelectorAll(" + json.dumps(row) +
             ")].filter(e=>e.getClientRects().length).map(e=>e.cells[1].innerText.trim()))===" +
             json.dumps(json.dumps(wanted,separators=(',',':'))))
        return len(wanted)

    def filter_scope():
        nav("Hands")
        click(stage, "Rush")
        wait("!!"+q(pos))
        steps = js("(()=>{const e="+q(pos)+";e.focus();return [...e.options].map(x=>x.value).indexOf('BTN');})()")
        assert steps >= 0
        QTest.keyClick(target(), Qt.Key.Key_Home)
        for _ in range(steps):
            QTest.keyClick(target(), Qt.Key.Key_Down)
        wait(q(pos)+".value==='BTN'")
        click('.filter-actions button[type=submit]')
        n = checked_ids("rush")
        click(stage, "Final")
        m = checked_ids("final")
        # In a cross-stage archive, neither a hand-level field nor its active
        # marker may be presented as if it affected tournament data.
        for name in ('Tournaments','Rush → Final'):
            nav(name)
            assert not js("!!"+q(pos)) and not js("!!"+q('.wb-heading-context .wb-scope'))
            assert js("!!"+q('.study-filters .filter-buyin select'))
        for name in ('Sessions','Settings','Leak Tracker','Decision Analysis'):
            nav(name)
            assert not js("!!"+q('.study-filters'))
        nav('Hands')
        assert js(q(pos)+".value")=="BTN"
        assert checked_ids('final') == m
        click('.filter-actions button[type=button]')
        wait(q(pos)+".value===''")
        return {"rushRows":n,"finalRows":m,"crossStageAndIndependentScopes":6,
                "positionRestored":True}

    def replay_roundtrip():
        with closing(connection()) as c:
            # Pick a genuinely supported decision for these data. No fixed
            # customer hand IDs, private text, or financial values are recorded.
            hand = next((r['id'] for r in candidates(c)['rows'] if r['reason'] is None),None)
            assert hand, 'Fixture must have a supported Final decision'
            frames = load_replay(c,hand)['frames']
        nav('Hands')
        click(stage, 'Final')
        search='.tracker-hands .archive-history input[type=search]'
        click(search)
        QTest.keyClick(target(), Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
        QTest.keyClicks(target(), hand)
        pick=row+' .replay-shortcut'
        try:
            wait(q(pick)+"?.closest('tr')?.cells[1]?.innerText.trim()==="+json.dumps(hand))
        except AssertionError as error:
            n=js(q(search)+".value.length")
            count=js("document.querySelectorAll("+json.dumps(pick)+").length")
            raise AssertionError(f'Selected archive hand not listed; query characters={n}, rows={count}') from error
        click(pick)
        wait("!!"+q('.floating-replayer .hr-analyze'))
        if js("!!"+q('.floating-replayer .hr-analyze .link')):
            click('.floating-replayer .hr-analyze .link')
        wait("!!"+q('.floating-replayer .hr-analyze button:not([disabled])'))
        slider = '.floating-replayer .hr-controls input[type=range]'
        street_selector = '.floating-replayer .hr-street'
        idx = int(js(q(slider)+".value"))
        before_street = js(q(street_selector)+".innerText")
        action = frames[idx]['action_count']
        assert frames[idx]['decision']['reason'] is None
        click('.floating-replayer .hr-analyze .btn')
        wait("document.querySelector('.workspace-page')?.dataset.page==='Decision Analysis'")
        wait(q('.ix-open-archive input')+"?.value==="+json.dumps(hand))
        selected = wait(q('.decision-pane select')+"?.selectedOptions?.[0]?.innerText")
        assert re.search(r'·\s*'+str(action)+r'\s',selected), 'Analyzer selected a different recorded action'
        click('.return-to-replay')
        wait(q(slider)+f"?.value==='{idx}'")
        assert js(q(street_selector)+".innerText")==before_street
        assert js(q('.floating-replayer')+".innerText.includes("+json.dumps(hand)+")")
        click('.floating-replay-title button:last-child')
        wait("!"+q('.floating-replayer'))
        return {"sameArchiveHand":True,"sameDecisionIndex":True,"sameTimelineFrameAndStreet":True}

    step('applied hand filter: exact Rush/Final source pages, cross-stage and retained scope',filter_scope)
    step('Final archive: replay → exact historical decision → same source and timeline frame',replay_roundtrip)
