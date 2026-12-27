"""Independent deck census and immutable historical targets on synthetic records."""
from itertools import combinations
from strategy_lab import blank, command, model


def test_physical_deck_partition():
    ranks = "AKQJT98765432"
    deck = [r+s for s in "shdc" for r in ranks]
    physical = {}
    for c, d in combinations(deck, 2):
        r, t = sorted((c[0], d[0]), key=ranks.index)
        hand = r+t+("" if r==t else "s" if c[1]==d[1] else "o")
        physical[frozenset((c,d))] = hand
    actual = [(frozenset((key[:2], key[2:])), hand) for hand, keys in model().items() for key in keys]
    assert len(model()) == 169
    assert len(actual) == len(set(pair for pair, _ in actual)) == 1326
    assert dict(actual) == physical
    assert all(len(keys) == (6 if len(hand)==2 else 4 if hand[-1]=="s" else 12)
               for hand, keys in model().items())


def test_targets_keep_original_suit_and_ignore_retries_or_reordered_rng(tmp_path):
    run = lambda action, **p: command(tmp_path/"training.sqlite3", dict(action=action, **p))
    original_actions = blank()["actions"]
    snap = dict(name="Test", actions=original_actions, context=dict(hero="BTN"))
    row = dict(id="synthetic", combo="KhAh", hand="AKs", choice="raise", roll=99_999_999)
    def log(spot, retry, answers):
        return run("study_finish", name="drill", data=dict(
            retry=retry, spots={"synthetic":spot}, answers=answers))
    before = dict(row, mix={"call":99_999_999, "raise":1})
    after = dict(row, combo="KhAh", mix={"call":40_000_000, "raise":60_000_000})
    original = log(snap, False, [before])
    log(snap, True, [before])
    log({**snap, "actions":list(reversed(original_actions))}, False, [after])
    log(snap, False, [after, dict(after, roll=None), dict(after, mix={"raise":100_000_000})])
    assert run("study_session", id=original)["answers"] == [before]
    assert run("study_distance", id="synthetic", spot=snap, rng=True) == [after,before]
    assert run("study_distance", id="synthetic", spot=snap, rng=False) == [dict(after, roll=None)]
