"""Public tournament structure and aggregate payout checks; no invented bounty assignment."""
import re
from decimal import Decimal as F
def cents(s):return F(s.replace(',',''))
def financial(b):
    def one(pattern):return re.search(pattern,b,re.M)[1]
    stake=cents(one(r"^Tournament #\d+, Mystery Battle Royale \$([\d.,]+)"))
    cost=[cents(x) for x in one(r'^Buy-in: (.+)$').replace('$','').split('+')]
    pool=cents(one(r'^Total Prize Pool: \$([\d.,]+)'))
    paid=cents(one(r'^You received a total of \$([\d,]+(?:\.\d+)?)[.]?\s*$'))
    ranks={};prizes={}
    for place,player,prize in re.findall(r'^\s*(\d+)(?:st|nd|rd|th)\s*:\s*([^,]+),\s*\$([\d.,]+)\s*$',b,re.M):
        assert player not in ranks,'duplicate player';ranks[player]=int(place);prizes[player]=cents(prize)
    assert set(ranks.values())==set(range(1,19)) and len(ranks)==18,'finishes not bijective'
    assert sum(cost)==stake and cost[1]==stake*F('.08'),'buy-in/fee mismatch'
    assert sum(prizes.values())==pool==stake*9,'standard pool not conserved'
    assert all(v==stake*{1:4,2:3,3:2}.get(ranks[n],0) for n,v in prizes.items()),'incorrect fixed place payout'
    assert paid>=prizes['Hero'],'less than base prize'
    return stake,ranks,prizes,paid
