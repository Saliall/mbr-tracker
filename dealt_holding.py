"""Known *dealt* Hero cards, never a later reveal or free-form summary."""
from functools import lru_cache
import re

PREFIX = "Dealt to Hero ["
CARD = r"[2-9TJQKA][cdhs]"
SPACE = r"[^\S\r\n]"
DEAL = re.compile(r"^Dealt to Hero \[" + SPACE + "*(" + CARD + ")(?:" + SPACE +
                  "+(" + CARD + "))?" + SPACE + r"*\]" + SPACE + r"*\r?$", re.MULTILINE)
# Only adjacent deal lines belong to the initial deal. A malformed tail, later
# action, or summary cannot supply preflop knowledge, even in an accepted file.
DEAL_PREAMBLE = re.compile(r"(?:[\r\n]|Dealt to [^\r\n]*\r?\n)*")


def cards(raw):
    if not isinstance(raw, str):
        return None
    start = 0
    if raw.startswith("Poker Hand #"):
        marker = "\n*** HOLE CARDS ***"
        index = raw.find(marker)
        if index < 0:
            return None
        start = index + len(marker)
    # Restrict the search to the initial run of actual deal lines. Never
    # search free-form metadata/summary text or trust a nickname substring.
    pos = raw.find(PREFIX, start)
    if pos < 0:
        return None
    m = DEAL.search(raw, pos)
    if m and start and not DEAL_PREAMBLE.fullmatch(raw, start, m.start()):
        return None
    if m and m[1] != m[2]:
        return (m[1], m[2]) if m[2] else (m[1],)
    return None


@lru_cache(maxsize=2652)
def label(a, b):
    from night_ranges import IDS, label as category
    return category((IDS[a], IDS[b]))


def holding(raw):
    pair = cards(raw)
    return label(*pair) if pair and len(pair)==2 else None


def has_card(raw, card):
    known = cards(raw) or ()
    if card in known:
        return True
    # Without the complete pair, absence is unknown (also through NOT).
    return False if len(known)==2 else None
