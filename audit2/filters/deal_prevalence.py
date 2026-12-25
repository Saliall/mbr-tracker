"""Count exposure to deal provenance defects from original files; no IDs/payload are printed."""
import collections
import sys

from audit2.filters.raw_oracle import hands
from dealt_holding import cards


def counts(path):
    out=collections.Counter()
    for hand in hands(path):
        out['hands']+=1
        before,_,after=hand.partition("*** SUMMARY ***")
        explicit=[l[len("Dealt to Hero ["):-1].split() for l in before.splitlines()
                  if l.startswith("Dealt to Hero [") and l.rstrip().endswith("]")]
        known=tuple(dict.fromkeys(card for group in explicit for card in group))
        out['multiple_explicit_deals']+=int(len(explicit)>1)
        out['initial_single']+=int(len(known)==1)
        out['initial_pair']+=int(len(known)==2)
        out['summary_deal_text']+=any(l.startswith("Dealt to Hero [") for l in after.splitlines())
        out['source_difference']+=int(tuple(cards(hand) or ())!=known)
    return dict(out)


if __name__=="__main__":
    print(counts(sys.argv[1]))
