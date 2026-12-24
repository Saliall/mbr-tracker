"""One-time transactional repair of direct C-bet defense on imported archives.

Caller owns the backup, transaction and version marker. No equity, raw hand,
positions, other stats, user goals or database identities are changed here.
"""
import json

from core import parse

STATS = ("Fold vs flop cbet","Fold vs Turn cbet","Fold vs River cbet")


def repair(c):
    """The terminal raw segment must contain at least two raises after the flop.
    This conservative superset permits raises on different streets. It neither
    trusts the damaged stat nor assumes h.actions serialisation/spacing.
    """
    if not c.in_transaction:
        raise RuntimeError("C-bet repair requires a migration transaction")
    scanned = changed = 0
    q = """SELECT id,raw,stage,net FROM hands WHERE stage IN ('rush','final') AND instr(raw,'*** FLOP ***')>0
           AND substr(raw,instr(raw,'*** FLOP ***')) LIKE '%: raises %: raises %'"""
    for ident,raw,stage,net in c.execute(q):
        scanned += 1
        hand = parse(raw)
        if hand.id != ident or hand.hero.won-hand.hero.paid != net or (
                hand.stage != stage and not (hand.stage=="unknown" and stage=="rush" and hand.table_size in (2,3,4))):
            raise ValueError("Stored hand does not reconcile with its source during C-bet repair")
        existing = {(name,k):(h,o) for name,k,h,o in c.execute(
            "SELECT name,stat,hits,opps FROM stats WHERE hand_id=? AND stat IN (?,?,?)",(ident,*STATS))}
        corrected = {(name,k):p.stats[k] for name,p in hand.players.items() for k in STATS if k in p.stats}
        dirty = existing != corrected
        if dirty:
            for n,k in existing.keys()-corrected.keys():
                c.execute("DELETE FROM stats WHERE hand_id=? AND name=? AND stat=?",(ident,n,k))
            for (n,k),count in corrected.items():
                if existing.get((n,k))!=count:
                    c.execute("INSERT OR REPLACE INTO stats VALUES(?,?,?,?,?)",(ident,n,k,*count))
        if stage=="final":
            row=c.execute("SELECT decisions FROM final_context WHERE hand_id=?",(ident,)).fetchone()
            if row is None:
                raise ValueError("Missing stored Final decision context during C-bet repair")
            saved = json.loads(row[0])
            old = {d["action_index"]:d for d in saved}
            if len(old)!=len(saved) or set(old)!={d["action_index"] for d in hand.decisions}:
                raise ValueError("Final decision anchors differ during C-bet repair")
            changed_context=False
            for d in hand.decisions:
                other=old[d["action_index"]]
                if (d["street"],d["action"])!=(other["street"],other["action"]):
                    raise ValueError("Conflicting Final decision during C-bet repair")
                # The Final decision-level ledger persists the flop defense mark;
                # do not replace unrelated fields with newly derived values.
                for k in STATS:
                    if other["marks"].get(k)!=d["marks"].get(k):
                        changed_context=True
                        if k in d["marks"]:other["marks"][k]=d["marks"][k]
                        else:other["marks"].pop(k,None)
            if changed_context:
                dirty=True
                c.execute("UPDATE final_context SET decisions=? WHERE hand_id=?",(json.dumps(saved),ident))
        changed += int(dirty)
    return dict(candidates=scanned,changed_hands=changed)
