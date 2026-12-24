"""Cross-discipline examples differing from math/filters' own fixtures.
Run with integrated source root as first PYTHONPATH entry.
"""
from core import parse
from ev import adjusted
from decision_state import decisions
from tests.test_decision_state import archive,FLOP,TURN,RIVER
from tests.test_real_integrity import ante_refund_hand
from line_filters import decode
import json


def main():
    # Earlier locked *main pot* remains unobservable even though the last
    # (side) wager consumes another stack only on the river.
    h=archive({"Hero":120,"S":60,"B":250}, "\n".join((
        "Hero: calls 20","S: calls 10","B: checks",FLOP,
        "S: bets 40 and is all-in","B: calls 40","Hero: calls 40",
        TURN,"B: checks","Hero: checks",RIVER,
        "B: bets 60","Hero: calls 60 and is all-in","*** SHOWDOWN ***")),300)
    assert adjusted(parse(h))==(180.,"unresolved")
    # No earlier jam; pot seen in full on river. Missing mucked hole cards
    # leave strategy/range EV unknown, not the achievable runout adjustment.
    hu=archive({"Hero":100,"B":100},"\n".join(("Hero: calls 10","B: checks",
        FLOP,"B: bets 20","Hero: calls 20",TURN,"B: checks","Hero: checks",
        RIVER,"B: bets 60 and is all-in","Hero: calls 60 and is all-in","*** SHOWDOWN ***")),200)
    assert adjusted(parse(hu))==(100.,"river")
    # High ante (> SB): treating the first refund as live would make the
    # player's live bet negative and fabricate a VPIP/limp decision.
    raw=ante_refund_hand().replace('(50/100(20))','(50/100(80))').replace(
        'Hero: posts the ante 20','Hero: posts the ante 80').replace('bet (17)','bet (77)')
    h=parse(raw);assert h.hero.paid==3 and h.hero.won==6 and not h.hero.stats and decisions(raw)==[]
    roster=json.dumps([[n,p.position,p.stack,p.paid,p.won,p.folded] for n,p in h.players.items()])
    out=decode(json.dumps(h.actions),json.dumps(h.board),h.bb,roster)
    assert 'Hero' not in out[2]['limp'] and 'Hero' not in out[2]['acted',0]
    print('PASS: side-pot earlier lock; genuine river-only; high-ante nominal call through parser/strict inspector/role filter')

if __name__=="__main__":main()
