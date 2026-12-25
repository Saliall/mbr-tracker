"""Known *dealt* Hero cards, never a later reveal or free-form summary."""
from functools import lru_cache
import re

PREFIX = "Dealt to Hero ["
CARD = r"[2-9TJQKA][cdhs]"
SPACE = r"[^\S\r\n]"
DEAL = re.compile(r"^Dealt to Hero \[" + SPACE + "*(" + CARD + ")(?:" + SPACE +
                  "+(" + CARD + "))?" + SPACE + r"*\]" + SPACE + r"*\r?$", re.MULTILINE)
def cards(raw):
    """Union of one/two named cards across the initial contiguous deal block."""
    if not isinstance(raw, str) or PREFIX not in raw:
        return None
    if "\r" in raw and "\n" not in raw:
        raw = raw.replace("\r", "\n")
    pos = 0
    if raw.startswith("Poker Hand #"):
        marker = "\n*** HOLE CARDS ***"
        index = raw.find(marker)
        if index < 0:
            return None
        pos = index + len(marker)
    known = []
    while pos < len(raw):
        end = raw.find("\n", pos)
        line = raw[pos:end if end >= 0 else len(raw)].rstrip()
        pos = end + 1 if end >= 0 else len(raw)
        if not line:
            continue
        if not line.startswith("Dealt to "):
            break
        if not line.startswith(PREFIX):
            continue
        m = DEAL.fullmatch(line)
        if not m or m[1] == m[2]:
            return None
        for card in m.groups():
            if card and card not in known:
                known.append(card)
        if len(known) > 2:
            return None
    return tuple(known) if known else None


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
