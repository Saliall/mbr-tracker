"""Synthetic SQLite drill-down check. Row counts are assertions, timings descriptive."""

import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from contextlib import closing
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.test_decision_state import archive, FLOP
from store import connect, import_paths
from explorer import explore
from night_stats import detail


def main():
    with TemporaryDirectory() as d, closing(connect(Path(d) / "db")) as c:
        raw = []
        for i in range(3):
            play = "BTN: raises 20 to 40\nSB: folds\nHero: "
            play += (
                f"calls 20\n{FLOP}\nHero: bets 40\nBTN: folds\nUncalled bet (40) returned to Hero"
                if i != 1
                else "folds\nUncalled bet (20) returned to BTN"
            )
            raw.append(
                archive(
                    dict.fromkeys(["BTN", "SB", "Hero"], 300),
                    play,
                    90 if i != 1 else 50,
                    winner="Hero" if i != 1 else "BTN",
                    size=5,
                    hero="[Ts Td]" if i < 2 else "[Ks Kd]",
                )
            )
        for i in range(2):
            play = f"Hero: raises 20 to 40\nSB: folds\nBB: calls 20\n{FLOP}\nBB: checks\nHero: bets 80\nBB: folds\nUncalled bet (80) returned to Hero"
            raw.append(
                archive(
                    dict.fromkeys(["Hero", "SB", "BB"], 300),
                    play,
                    90,
                    size=5,
                    hero="[Ts Td]" if not i else "[Ks Kd]",
                )
            )
        p = Path(d) / "a.txt"
        p.write_text(
            "\n".join(h.replace("BR9", f"BR{i + 1}") for i, h in enumerate(raw))
        )
        assert import_paths(c, [p]) == ({"rush": 5}, [])
        # Replicate only fields needed by these read paths. This deliberately
        # stresses the opener predicate on nearly the whole archive. Raw hands
        # retain the seed number and are not intended for import or replay.
        c.execute("create temp table copies(orig text,id text)")
        c.executemany(
            "insert into copies values(?,?)",
            (
                (
                    "BR" + str(1 + i % 3 if i < 74633 else 4 if i < 74643 else 5),
                    "BR" + str(100 + i),
                )
                for i in range(74995)
            ),
        )
        for table, field in [
            ("hands", "id"),
            ("players", "hand_id"),
            ("stats", "hand_id"),
        ]:
            cols = ",".join(
                "x.id" if r[1] == field else "z." + r[1]
                for r in c.execute("pragma table_info(" + table + ")")
            )
            cond = (
                " WHERE z.name='Hero' AND z.stat IN ('Call vs open','Flop cbet')"
                if table == "stats"
                else ""
            )
            c.execute(
                f"insert into {table} select {cols} from copies x join {table} z on z.{field}=x.orig"
                + cond
            )
        c.commit()
        assert c.execute("select count(*) from hands").fetchone()[0] == 75000
        q = dict(
            stage="rush",
            popup_scope=dict(
                position="BB", opener="BTN", blind=True, direct=True, depth="mid10"
            ),
            stat="Call vs open",
            hits=True,
        )
        t = perf_counter()
        s = explore(c, dict(q, summary_only=True))
        print(
            "summary",
            s["hits"],
            s["opportunities"],
            s["current"]["net_bb"],
            perf_counter() - t,
            flush=True,
        )
        assert (
            s["hits"] == 49757
            and s["opportunities"] == 74636
            and s["current"]["net_bb"] == s["hits"] * 2.5
        )
        t = perf_counter()
        r = explore(
            c,
            dict(
                q,
                cohort=True,
                page=True,
                offset=100,
                popup_scope=dict(q["popup_scope"], holding="TT"),
            ),
        )
        print(
            "TT",
            r["count"],
            r["cohort"]["current"]["net_bb"],
            perf_counter() - t,
            flush=True,
        )
        assert r["count"] == r["cohort"]["current"]["hands"] == 24879
        q = dict(
            stage="rush",
            cbet_filter=dict(mode="hero", street=1, band="pot", reaction="sample"),
        )
        m = detail(c, dict(q, stat="@sample"))
        assert m["seen"] == 364 and m["classes"]["TT"]["hands"] == 11
        for f, n in [({}, 364), ({"holding": "TT"}, 11)]:
            t = perf_counter()
            r = explore(c, dict(q, page=True, cohort=True, popup_scope=f))
            print(
                "Cbet",
                r["count"],
                r["cohort"]["current"]["net_bb"],
                perf_counter() - t,
                flush=True,
            )
            assert r["count"] == n and r["cohort"]["current"]["net_bb"] == n * 2.5


if __name__ == "__main__":
    main()
