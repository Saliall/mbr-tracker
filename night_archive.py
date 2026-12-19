"""Read-only adapters for the active desktop archive."""

import re
from decision_state import decisions
from night_math import describe, prefix


def archived(c, ident):
    if not isinstance(ident, str) or not re.fullmatch(r"BR[0-9]{1,32}", ident):
        raise ValueError("Invalid archive hand ID")
    row = c.execute("SELECT raw,stage,tournament FROM hands WHERE id=?", (ident,)).fetchone()
    if row is None:
        raise ValueError("Hand is not in the active archive")
    if row["stage"] != "final":
        raise ValueError("Only archived Final hands can be modeled")
    return row


def equity_reason(state):
    if state["stage"] != "final":
        return "Final only"
    if not state["hole"] or not all(state["hole"]) or not all(state["board"]):
        return "Hero or the already-dealt board has unknown cards"
    if len(active_opponents(state)) != 1:
        return "Equity needs exactly one opponent still in the pot"
    return None


def active_opponents(state):
    return [n for n,p in state["players"].items() if n!="Hero" and not p["folded"]]


def decision_labels(raw):
    from night_analyzer import supported
    out=[]
    for s in decisions(raw):
        opponents=active_opponents(s)
        named=opponents[0] if len(opponents)==1 else None
        hero=s["players"]["Hero"]
        out.append(dict(reason=supported(s), equity_reason=equity_reason(s), index=s["index"],
                        action_index=s["action_index"], street=s["street"], call=s["call"], pot=s["pot"],
                        legal=s["legal"], board=s["board"], hole=s["hole"], player_count=len(s["players"]),
                        opponent=named, position=hero["position"], behind=hero["stack"], bb=s["bb"],
                        opponent_behind=s["players"][named]["stack"] if named else None))
    return out


def candidates(c, cursor=None):
    """Bound each request; allow continuing without dropping an unchecked suffix."""
    params=[]
    boundary=""
    if cursor:
        if (not isinstance(cursor,list) or len(cursor)!=2
                or not all(isinstance(v,str) and len(v)<=40 for v in cursor)):
            raise ValueError("Invalid archive cursor")
        boundary=" AND (played,id)<(?,?)"
        params.extend(cursor)
    records=c.execute("SELECT id,played,buyin,raw FROM hands WHERE stage='final'"+boundary
                      +" ORDER BY played DESC,id DESC LIMIT 501",params)
    rows=[]
    inspected=0
    tail=None
    more=False
    for row in records:
        if inspected==500 or len(rows)>=24:
            more=True
            break
        inspected+=1
        tail=[row["played"],row["id"]]
        try:
            available=[s for s in decision_labels(row["raw"]) if s["equity_reason"] is None]
        except (ValueError, KeyError, IndexError):
            continue
        if not available:
            continue
        moment=next((s for s in reversed(available) if s["reason"] is None),available[-1])
        rows.append(dict(moment,id=row["id"],played=row["played"],buyin=row["buyin"]))
    return dict(rows=rows,scanned=inspected,next=tail if more else None)

def route(c, kind, payload, *, database_id):
    if kind == "night_candidates":
        return candidates(c,payload.get("cursor"))
    if kind == "night_context":
        row = archived(c, payload.get("hand"))
        return dict(decisions=decision_labels(row["raw"]), tournament=row["tournament"], database_id=database_id)
    if kind == "night_table":
        s = load_prefix(c, payload, database_id=database_id)
        return dict(bb=s["bb"],pot=s["pot"],call=s["call"],board=s["board"],hole=s["hole"],street=s["street"],
                    players=[dict(name=n,seat=p["seat"],position=p["position"],stack=p["stack"],
                                  paid=p["paid"],folded=p["folded"]) for n,p in s["players"].items()],
                    actions=[dict(street=a["street"],player=a["player"],kind=a["kind"],delta=a["delta"])
                             for a in s["actions"] if a["kind"] not in ("collect","rake")])
    if kind == "night_model":
        s = load_prefix(c, payload, database_id=database_id)
        return describe(s, payload.get("profile") or {}, payload.get("complete"))
    raise ValueError("Unknown night command")


def load_prefix(c, payload, *, database_id):
    if payload.get("database_id") != database_id:
        raise ValueError("Active archive changed; reload the decision")
    row = archived(c, payload.get("hand"))
    return prefix(row["raw"], payload.get("index"))
