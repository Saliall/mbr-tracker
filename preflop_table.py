"""Exact known-card heads-up preflop counts, independent of pot sizes.

The bundled data is an immutable little-endian resource. The digest covers
the format header and all records. Missing, damaged or incompatible data
must leave the native exhaustive evaluator available.
"""
from functools import lru_cache
import hashlib
from itertools import permutations
from pathlib import Path
import struct
import sys

BOARDS = 1712304
TABLE_SIZE = 47008
HEADER = struct.Struct("<8sII")
RECORD = struct.Struct("<III")
MAGIC = b"MBRHU001"
DIGEST = "fc0cd21dae824b3374e4aade78235ab02bd5b8d7653882542cd7ee287f451cc1"
SUITS = tuple(tuple((c & ~3) + p[c & 3] for c in range(52))
              for p in permutations(range(4)))


def canonical(cards):
    """Minimum packed key over all suit permutations and both player orders."""
    if len(cards) != 4 or len(set(cards)) != 4 or any(not 0 <= c < 52 for c in cards):
        return None
    a, b, c, d = cards
    best, reversed_players = 1 << 24, False
    for p in SUITS:
        x, y = p[a], p[b]
        u, v = p[c], p[d]
        left = (min(x, y) << 6) | max(x, y)
        right = (min(u, v) << 6) | max(u, v)
        swap = left > right
        key = ((right << 12) | left) if swap else ((left << 12) | right)
        if key < best:
            best, reversed_players = key, swap
    return best, reversed_players


def decode(key):
    return tuple((key >> shift) & 63 for shift in (18, 12, 6, 0))


def read_table(path):
    try:
        with path.open("rb") as stream:
            raw = stream.read(HEADER.size + RECORD.size * TABLE_SIZE + 1)
    except OSError:
        return None
    if (len(raw) != HEADER.size + RECORD.size * TABLE_SIZE
            or hashlib.sha256(raw).hexdigest() != DIGEST
            or HEADER.unpack_from(raw) != (MAGIC, TABLE_SIZE, BOARDS)):
        return None
    return raw


@lru_cache(maxsize=1)
def table():
    return read_table(Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "preflop_equity.bin")


def lookup(cards):
    representative = canonical(cards)
    raw = table()
    if representative is None or raw is None:
        return None
    key, swapped = representative
    lo, hi = 0, TABLE_SIZE
    while lo < hi:
        mid = (lo + hi) // 2
        k, wins, ties = RECORD.unpack_from(raw, HEADER.size + mid * RECORD.size)
        if k < key:
            lo = mid + 1
        elif k > key:
            hi = mid
        else:
            if wins + ties > BOARDS:
                return None
            return (BOARDS - wins - ties if swapped else wins), ties
    return None


def payout(cards, masks, amounts):
    if (not 1 <= len(masks) <= 9 or any(type(m) is not int for m in masks)
            or any(type(a) is not int for a in amounts)):
        # Preserve native ctypes coercion/rejection of non-int inputs.
        return None
    counts = lookup(cards)
    if counts is None:
        return None
    wins, ties = counts
    # Match the native shares[1], shares[2] accumulation and float order.
    # A mask containing only Hero pays irrespective of the board.
    guaranteed = sum(a for m, a in zip(masks, amounts) if m & 3 == 1)
    contested = sum(a for m, a in zip(masks, amounts) if m & 3 == 3)
    return (float(guaranteed * BOARDS + contested * wins)
            + float(contested * ties) / 2) / BOARDS
