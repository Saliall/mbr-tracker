"""Offline Final reports. No Tk dependency. Run python final_tables.py --help."""

import argparse
from limit_key import limit_key
from ev_coverage import uncovered, missing_status
from collections import Counter
from contextlib import closing
from dataclasses import dataclass, fields
import json
import math
from typing import Protocol, get_args

import store


@dataclass(frozen=True)
class Filters:
    position: str | None = None
    min_bb: float | None = None
    max_bb: float | None = None
    min_vs_bb: float | None = None
    max_vs_bb: float | None = None
    level: int | None = None
    bb: int | None = None
    participants: int | None = None
    active: int | None = None
    prior: str | None = None
    facing_push: bool | None = None
    buyin: str | None = None
    date_from: str | None = None
    date_to: str | None = None

    def __post_init__(self):
        for x in (self.min_bb, self.max_bb, self.min_vs_bb, self.max_vs_bb):
            if x is not None and (not math.isfinite(x) or x < 0):
                raise ValueError("invalid stack")
        for lo, hi in [(self.min_bb, self.max_bb), (self.min_vs_bb, self.max_vs_bb)]:
            if lo is not None and hi is not None and lo >= hi:
                raise ValueError("empty stack range")
        for n in (self.participants, self.active):
            if n is not None and n not in range(2, 10):
                raise ValueError("expected 2..9 players")


class Valuation(Protocol):
    """Separate future models own their required external inputs and units."""

    def __call__(self, hand_id: str) -> float | None: ...


def _select(f, decision=False):
    source = """ FROM final_context x JOIN hands h ON h.id=x.hand_id
                 JOIN players p ON p.hand_id=h.id AND p.name='Hero' """
    if decision:
        source += " JOIN json_each(x.decisions) d ON 1 "
    clauses = ["h.stage='final'"]
    args = []
    for key, col, op in [
        ("position", "p.position", "="),
        ("level", "h.level", "="),
        ("bb", "h.bb", "="),
        ("participants", "x.participants", "="),
        ("buyin", "h.buyin", "="),
        ("date_from", "h.played", ">="),
        ("date_to", "h.played", "<"),
        ("min_bb", "effective_bb", ">="),
        ("max_bb", "effective_bb", "<"),
        ("min_vs_bb", "vs_bb", ">="),
        ("max_vs_bb", "vs_bb", "<"),
        ("active", "active", "="),
        ("prior", "prior", "="),
        ("facing_push", "facing_push", "="),
    ]:
        val = getattr(f, key)
        if val is None:
            continue
        if "." not in col:
            col = f"json_extract(d.value,'$.{col}')" if decision else "x." + col
        clauses.append(col + op + "?")
        args.append(limit_key(val) if key=="buyin" else val)
    return source + " WHERE " + " AND ".join(clauses), args


def hands(c, filters=Filters()):
    """Stream each hand once, never joining on multiple decisions."""
    sql, args = _select(filters)
    query = """SELECT h.id,h.played,h.tournament,h.level,h.bb,p.position,x.participants,
              p.effective_bb start_bb,x.effective_bb,x.vs_bb,x.active,x.prior,x.facing_push,
              h.net chips,h.ev chip_ev,h.ev_status, (p.stack+h.net=0) hero_out,
              (SELECT count(*) FROM players q WHERE q.hand_id=h.id
               AND q.stack-q.paid+q.won=0) busted,
              (SELECT json_group_object(stat,json_array(hits,opps)) FROM stats s
               WHERE s.hand_id=h.id AND s.name='Hero') stats"""
    for row in c.execute(query + sql + " ORDER BY h.played,h.id", args):
        item = dict(row)
        item["stats"] = json.loads(item["stats"])
        yield item


def decisions(c, filters=Filters(), street=None):
    sql, args = _select(filters, True)
    if street is not None:
        sql += " AND json_extract(d.value,'$.street')=?"
        args.append(street)
    for row in c.execute(
        "SELECT h.id,p.position,d.key,d.value" + sql + " ORDER BY h.played,h.id,d.key",
        args,
    ):
        yield dict(id=row[0], position=row[1], index=row[2], **json.loads(row[3]))


def _rates(hits, opps):
    return {
        k: dict(hits=hits[k], opps=n, pct=100 * hits[k] / n)
        for k, n in sorted(opps.items())
        if n
    }


def decision_report(c, filters=Filters(), street=None):
    hits, opps = Counter(), Counter()
    n = 0
    for d in decisions(c, filters, street):
        n += 1
        hits.update(d["marks"])
        opps.update(d["marks"].keys())
    return dict(decisions=n, stats=_rates(hits, opps))


class _Totals:
    def __init__(self):
        self.busted = self.hero_out = 0
        self.chips = self.n = 0
        self.ev = self.actual_bb = self.ev_bb = 0.0
        self.missing_ev = self.not_covered = self.missing_status = 0
        self.status, self.hits, self.opps = Counter(), Counter(), Counter()
        self.sums, self.coverage = Counter(), Counter()

    def add(self, hand, extra):
        self.n += 1
        self.hero_out += hand["hero_out"]
        self.busted += hand["busted"]
        self.chips += hand["chips"]
        self.missing_ev += int(hand["chip_ev"] is None)
        if hand["chip_ev"] is not None: self.ev += hand["chip_ev"]
        self.actual_bb += hand["chips"] / hand["bb"]
        if hand["chip_ev"] is not None: self.ev_bb += hand["chip_ev"] / hand["bb"]
        self.status[hand["ev_status"] or "missing_status"] += 1
        self.not_covered += int(uncovered(hand["chip_ev"],hand["ev_status"]))
        self.missing_status += int(missing_status(hand["ev_status"]))
        for k, (a, b) in hand["stats"].items():
            self.hits[k] += a
            self.opps[k] += b
        for k, v in extra.items():
            if v is not None:
                self.sums[k] += v
                self.coverage[k] += 1

    def result(self, models):
        return dict(
            n=self.n,
            busted=self.busted,
            hero_out=self.hero_out,
            chips=self.chips,
            chip_ev=self.ev if not self.missing_ev else None,
            allin_ev_delta=self.ev - self.chips if not self.missing_ev else None,
            bb100=100 * self.actual_bb / self.n if self.n else None,
            evbb100=100 * self.ev_bb / self.n if self.n and not self.missing_ev else None,
            ev_status=dict(self.status),
            unresolved=self.not_covered, missing_numeric=self.missing_ev, missing_status=self.missing_status,
            stats=_rates(self.hits, self.opps),
            extensions={
                k: dict(value=self.sums.get(k), covered=self.coverage[k])
                for k in models
            },
        )


def report(c, filters=Filters(), *, models: dict[str, Valuation] | None = None):
    models = models or {}
    total, positions = _Totals(), {}
    for hand in hands(c, filters):
        extra = {k: fn(hand["id"]) for k, fn in models.items()}
        total.add(hand, extra)
        pos = hand["position"]
        if pos not in positions:
            positions[pos] = _Totals()
        positions[pos].add(hand, extra)
    return dict(
        total=total.result(models),
        positions={p: t.result(models) for p, t in positions.items()},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db", help="existing SQLite database; default tracker.sqlite3"
    )
    parser.add_argument(
        "--mode",
        choices=("report", "hands", "decisions", "decision-report"),
        default="report",
    )
    parser.add_argument(
        "--street", type=int, choices=range(4), help="decision modes only"
    )
    for field in fields(Filters):
        flag = "--" + field.name.replace("_", "-")
        if field.name == "facing_push":
            parser.add_argument(flag, action=argparse.BooleanOptionalAction)
        else:
            parser.add_argument(flag, type=get_args(field.type)[0])
    args = parser.parse_args()
    if args.street is not None and not args.mode.startswith("decision"):
        parser.error("--street needs a decision mode")
    from pathlib import Path

    path = Path(args.db) if args.db else store.db_path()
    if not path.is_file():
        parser.error("database not found")
    f = Filters(**{k.name: getattr(args, k.name) for k in fields(Filters)})
    with closing(store.connect(path)) as c:
        if args.mode == "report":
            result = report(c, f)
        elif args.mode == "decision-report":
            result = decision_report(c, f, args.street)
        else:
            result = list(
                hands(c, f) if args.mode == "hands" else decisions(c, f, args.street)
            )
        print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
