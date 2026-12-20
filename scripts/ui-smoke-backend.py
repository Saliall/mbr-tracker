"""Browser fixtures through the real desktop command handler, with temporary SQLite."""
import json
import os
from pathlib import Path
import sys
import tempfile

from desktop import run
from tests.fixtures import allin, walk
from tests.test_final_tables import history


def main():
    with tempfile.TemporaryDirectory() as folder:
        os.environ["LOCALAPPDATA"] = folder
        root = Path(folder)
        archived = root / "synthetic.txt"
        n = 36
        archives = []
        final_count = 0
        for i in range(n):
            date = f"2026/01/{1 + i // 4:02d}"
            fee = "1" if i % 4 else "3"
            tournament = str(i + 1)

            def stamp(raw, time):
                return (raw.replace("Tournament #1,", f"Tournament #{tournament},")
                        .replace("Royale $1 ", f"Royale ${fee} ")
                        .replace("2026/01/01 00:00:00", f"{date} {time}"))

            if i % 3 == 2:
                raw = allin(i + 1).replace("As Ad", "TEMP").replace("Ks Kd", "As Ad")
                raw = raw.replace("TEMP", "Ks Kd").replace("Hero collected", "UTG collected")
                archives.append(stamp(raw, "12:00:00"))
            elif i % 3 == 1:
                raw = walk(i + 1)
                # Same valid 5-max walk; observe Hero as a folded early seat instead of BB.
                raw = (raw.replace("Hero", "HERO_TMP").replace("UTG", "Hero")
                       .replace("HERO_TMP", "UTG").replace("Dealt to UTG", "Dealt to Hero"))
                archives.append(stamp(raw, "12:00:00"))
            else:
                archives.append(stamp(allin(i + 1), "12:00:00"))
                names = [("Hero", 242), *[(f"P{k}", 200) for k in range(1, 9)]]
                raw = history(
                    names, "\n".join(f"{name}: folds" for name, _ in names[:-1]), 30,
                    winner="P8", ident=900 + i, button=7,
                )
                archives.append(stamp(raw, "13:00:00"))
                final_count += 1
        from tests.test_night_analyzer import river
        archives.append(river().replace("#BR9:", "#BR9900:"))
        final_count += 1
        if os.environ.get("MBR_PRO_SMOKE"):
            from tests.test_alpha8_stats import DELAY, OPEN_JAM, hu
            archives.extend([hu(OPEN_JAM,40,ident=875),hu(DELAY,80,ident=876)])
            final_count += 2
            if os.environ.get("MBR_TACTICAL_SCREEN"):
                from tests.test_decision_state import archive
                for index,size in enumerate((40,50,80),1):
                    raw=archive({"V":250,"S":250,"Hero":250},f"V: raises {size-20} to {size}\nS: folds\nHero: folds\nUncalled bet ({size-20}) returned to V",50,winner="V",size=5)
                    archives.append(raw.replace("#BR9:",f"#BR{880+index}:"))
                    n+=1
                for i,(hero,opener) in enumerate(((500,300),(200,300),(300,300))):
                    max_call=min(hero,opener)
                    action=(f"Other: raises {opener-20} to {opener} and is all-in\nHero: "
                            + ("folds"+f"\nUncalled bet ({opener-20}) returned to Other\nOther collected 40 from pot" if i==1 else
                               f"calls {max_call-20}"+(" and is all-in" if hero==max_call else "")+
                               "\n*** FLOP *** [2s 3d 4c]\n*** TURN *** [2s 3d 4c] [5h]\n*** RIVER *** [2s 3d 4c 5h] [9d]"+
                               f"\nHero collected {2*max_call} from pot"))
                    archives.append(hu(action,40 if i==1 else 2*max_call,hero=hero,other=opener,hero_button=False,ident=890+i))
                    final_count+=1

        archived.write_text("\n".join(archives), encoding="utf-8")
        counts, errors = run("import", [str(archived)])
        if errors or counts.get("rush") != n or counts.get("final") != final_count:
            raise RuntimeError(f"Synthetic fixture import failed: {counts}, {errors}")
        alternate = run("database", {"action": "create", "name": "Beta alternate"})
        run("database", {"action": "switch", "key": alternate})
        alt_file = root / "alternate.txt"
        alt_file.write_text(
            allin().replace("As Ad", "TEMP").replace("Ks Kd", "As Ad")
            .replace("TEMP", "Ks Kd").replace("Hero collected", "UTG collected"),
            encoding="utf-8",
        )
        alt_counts, alt_errors = run("import", [str(alt_file)])
        if alt_errors or alt_counts.get("rush") != 1:
            raise RuntimeError(f"Alternate synthetic import failed: {alt_counts}, {alt_errors}")
        run("database", {"action": "switch", "key": 1})
        print(json.dumps({"ready": True}), flush=True)
        for line in sys.stdin:
            ident, command, payload = json.loads(line)
            try:
                if command == "import":  # Native chooser is replaced by the synthetic path.
                    payload = [str(archived)]
                print(json.dumps([ident, run(command, payload), None]), flush=True)
            except Exception as error:  # Keep the command framing after a rejected request.
                print(json.dumps([ident, None, str(error)]), flush=True)


if __name__ == "__main__":
    main()
