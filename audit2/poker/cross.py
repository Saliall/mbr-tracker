"""Cross-review aid: sibling stage-II oracles as subjects, not expected answers."""
from collections import Counter
import json
from fractions import Fraction
from scan import raws, scan


def filter_hits(path):
    from audit2.filters.raw_oracle import parse
    keys={"3bet":"threebet","4bet":"fourbet","Squeeze":"squeeze","Fold vs 3bet":"fold_threebet","Fold vs 4bet":"fold_fourbet"}
    result=Counter()
    for raw in raws(path):
        own={}
        scan(raw,own)
        other=parse(raw).event
        for key,event in keys.items():
            if bool(own.get(key,[0])[0])!=(event in other):result["mismatch_"+key]+=1
        result["hands"]+=1
    return dict(result)


def physical():
    from audit2.math.pot_oracle import claims,value
    # 7 chips of folded money; all three live pay 100 and only B/C pay
    # another 100. Last player actually shoved 300 but got 100 back before
    # settlement. A/AA loses MAIN exactly to a live K or Q (4/42).
    board=("2c","3d","7h","9s")
    hole={"Hero":("As","Ad"),"B":("Kh","Kc"),"C":("Qs","Qd")}
    funded={"Hero":100,"B":200,"C":200,"Dead":7}
    pots=claims(funded,tuple(hole))
    assert pots=={("Hero","B","C"):307,("B","C"):200}
    assert value(hole,board,pots)==(Fraction(307*38,42),42)
    assert value(hole,board,pots,"B")== (Fraction(307*2+200*40,42),42)
    assert value(hole,board,pots,"C")== (Fraction(307*2+200*2,42),42)
    # Conditional alternative exposes both remaining kings in a folded hand.
    # This is deliberately not the product convention. Two Q remain and A
    # wins 38 of 40. Adding known dead cards must remove rivers but never pay
    # a folded seat.  Without conditioning A wins 38/42 (above).
    assert value(dict(hole,Dead=("Kd","Ks")),board,pots)==(Fraction(307*38,40),40)
    return True


if __name__=="__main__":
    import sys
    print(json.dumps({"filter":filter_hits(sys.argv[1]),"physical_settlement":physical()}))
