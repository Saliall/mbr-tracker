"""One definition of a known *dealt* Hero holding, not a later public reveal."""
from functools import lru_cache
import re

# The importer splits the text between brackets on whitespace (not exactly
# one space). Never search for cards past the end of the actual deal line.
PREFIX = "Dealt to Hero ["
CARD = r"[2-9TJQKA][cdhs]"
SPACE = r"[^\S\r\n]"
DEAL = re.compile(r"^Dealt to Hero \[" + SPACE + "*(" + CARD + ")" + SPACE +
                  "+(" + CARD + ")" + SPACE + r"*\]" + SPACE + r"*\r?$", re.MULTILINE)


def cards(raw):
    if not isinstance(raw, str):
        return None
    start = raw.find(PREFIX)
    if start < 0:
        return None
    m = DEAL.match(raw, start) or DEAL.search(raw, start)
    if m and m[1] != m[2]:
        return m[1], m[2]
    return None


@lru_cache(maxsize=2652)
def label(a, b):
    from night_ranges import IDS, label as category
    return category((IDS[a], IDS[b]))


def holding(raw):
    pair = cards(raw)
    return label(*pair) if pair else None


def has_card(raw, card):
    pair = cards(raw)
    return card in pair if pair else None
