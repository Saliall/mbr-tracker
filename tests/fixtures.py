"""Generated PokerCraft examples; no real hand histories."""
from test_core import HAND


def walk(hand_id=1, sb=10, bb=20, ante=4):
    """Five-max BB walk: four folds, no voluntary investment."""
    stack = 100 * bb + ante
    return f"""Poker Hand #BR{hand_id}: Tournament #1, Mystery Battle Royale $1 Hold'em No Limit - Level1({sb}/{bb}({ante})) - 2026/01/01 00:00:00
Table '1' 5-max Seat #1 is the button
Seat 1: BTN ({stack} in chips)
Seat 2: SB ({stack} in chips)
Seat 3: Hero ({stack} in chips)
Seat 4: UTG ({stack} in chips)
Seat 5: CO ({stack} in chips)
BTN: posts the ante {ante}
SB: posts the ante {ante}
Hero: posts the ante {ante}
UTG: posts the ante {ante}
CO: posts the ante {ante}
SB: posts small blind {sb}
Hero: posts big blind {bb}
*** HOLE CARDS ***
Dealt to Hero [As Ad]
UTG: folds
CO: folds
BTN: folds
SB: folds
Hero collected {5 * ante + sb + bb} from pot
*** SUMMARY ***
Total pot {5 * ante + sb + bb} | Rake 0
"""


def allin(hand_id=1):
    return HAND.replace("#BR1:", f"#BR{hand_id}:", 1)


def unknown_walk(hand_id=1):
    """Physically valid isolated HU header, with no evidence of Rush/Final."""
    return f"""Poker Hand #BR{hand_id}: Tournament #99, Mystery Battle Royale $1 Hold'em No Limit - Level1(10/20(4)) - 2026/01/01 00:00:00
Table '99' 2-max Seat #1 is the button
Seat 1: Villain (2004 in chips)
Seat 2: Hero (2004 in chips)
Villain: posts the ante 4
Hero: posts the ante 4
Villain: posts small blind 10
Hero: posts big blind 20
*** HOLE CARDS ***
Dealt to Hero [As Ad]
Villain: folds
Hero collected 38 from pot
*** SUMMARY ***
Total pot 38 | Rake 0
"""
