"""Finite GG EU publication snapshot, not historical application to all skins.
Source https://ggpoker.eu/poker-games/mystery-battle-royale/ as checked 2026-12-24.
Monetary inputs below are integer USD cents; strip identifiers, never estimate payouts
from stored hands. Do not fetch a changing website in offline tests.
"""
from decimal import Decimal
import json
from pathlib import Path


def check():
    table=json.loads((Path(__file__).resolve().parents[2]/'mbr_math/rules.json').read_text())
    # stake cents -> (three place prizes, 10 bounty prizes, first & final two frequencies /100M)
    fixtures=[
        (25,[100,75,50],[500000,25000,2500,250,50,37,25,18,13,6],(30,35046650,27048920)),
        (100,[400,300,200],[1000000,100000,10000,1000,200,150,100,75,50,25],(60,33704460,28391080)),
        (300,[1200,900,600],[3000000,300000,30000,3000,600,450,300,225,150,75],(80,32904480,29191040)),
        (1000,[4000,3000,2000],[10000000,1000000,100000,10000,2000,1500,1000,750,500,250],(100,32104500,29991000)),
        (2500,[10000,7500,5000],[25000000,2500000,250000,25000,5000,3700,2500,1800,1300,600],(100,33618140,28477360)),
    ]
    out={}
    for stake,prizes,values,(a,b,c) in fixtures:
        value=Decimal(stake)/100
        x=table["limits"][format(value.normalize(),"f")]
        counts=[a,400,4000,3500000,3600000,3800000,4000000,23000000,b,c]
        assert [Decimal(str(i))*100 for i in x["usd"]]==values
        assert [Decimal(str(i))*100 for i in x["payouts"]]==prizes
        assert int(table["denominator"])==sum(counts)==100_000_000 and x["counts"]==counts
        out[format(value,"f")]=str(Decimal(sum(x*n for x,n in zip(values,counts)))/10_000_000_000)
    return out


if __name__=="__main__":print(json.dumps(check(),indent=2))
