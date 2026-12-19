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
    return [dict(index=s["index"], action_index=s["action_index"], street=s["street"],
                 call=s["call"], pot=s["pot"], legal=s["legal"],
                 board=s["board"], hole=s["hole"], player_count=len(s["players"]))
            for s in decisions(raw)]


def route(c, kind, payload):
    if kind == "night_context":
        row = archived(c, payload.get("hand"))
        return dict(decisions=decision_labels(row["raw"]), tournament=row["tournament"])
    if kind == "night_model":
        row = archived(c, payload.get("hand"))
        s = prefix(row["raw"], payload.get("index"))
        return describe(s, payload.get("profile") or {}, payload.get("complete"))
    raise ValueError("Unknown night command")


def load_prefix(c, payload):
    row = archived(c, payload.get("hand"))
    return prefix(row["raw"], payload.get("index"))
