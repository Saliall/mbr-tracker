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


def decision_labels(raw):
    from night_analyzer import supported
    return [dict(reason=supported(s), index=s["index"], action_index=s["action_index"], street=s["street"],
                 call=s["call"], pot=s["pot"], legal=s["legal"],
                 board=s["board"], hole=s["hole"], player_count=len(s["players"]))
            for s in decisions(raw)]


def route(c, kind, payload, *, database_id):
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
