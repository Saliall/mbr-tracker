"""Standalone ZIP reader; no product import and no private identifiers in output."""
import argparse
from collections import Counter
import io
from decimal import Decimal
import re
import zipfile


def members(z):
    with zipfile.ZipFile(z) as archive:
        for i in archive.infolist():
            if i.filename.lower().endswith(".zip"):
                yield from members(io.BytesIO(archive.read(i)))
            elif i.filename.lower().endswith(".txt"):
                yield archive.read(i).decode("utf-8-sig")


def run(z):
    counts=Counter();seen=set()
    for txt in members(z):
        parts=re.split(r"(?m)(?=^(?:Tournament #|Poker Hand #))",txt)
        for part in parts:
            m=re.match(r"^Tournament #(\d+),",part)
            if not m:continue
            counts["summary_records"]+=1
            seen.add(m[1])
            rows=part.splitlines()
            buy=re.search(r"Mystery Battle Royale \$([0-9.,]+),",rows[0])
            prices=[l.strip() for l in rows if l.strip().startswith("Buy-in: ")]
            if buy and len(prices)==1:
                parts=prices[0].removeprefix("Buy-in: ").split("+")
                if all(re.fullmatch(r"\$[0-9]+(?:[.,][0-9]+)?",s.strip()) for s in parts):
                    counts["component_sums_checked"]+=1
                    total_cost=sum(Decimal(s.strip()[1:].replace(",",".")) for s in parts)
                    counts["nominal_component_contradictions"]+=int(total_cost!=Decimal(buy[1].replace(",",".")))
            rank=[l for l in rows if re.fullmatch(r"\d+(?:st|nd|rd|th)\s*:\s*Hero,\s*\$[\d.,]+",l.strip())]
            total=[l.strip() for l in rows if l.strip().startswith("You received a total of $")]
            if len(rank)!=1 or len(total)!=1:continue
            rankv=Decimal(rank[0].strip().split("$")[1].replace(",","."))
            cash=Decimal(total[0].split("$")[1].removesuffix(".").replace(",","."))
            counts["paired_rank_and_total"]+=1
            counts["indented_rank"]+=int(rank[0]!=rank[0].lstrip())
            counts["contradiction"]+=int(cash<rankv)
            counts["masked_by_indent"]+=int(cash<rankv and rank[0]!=rank[0].lstrip())
    return {"unique_tournaments":len(seen),**dict(counts)}


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("archive");print(run(p.parse_args().archive))
