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
        archived.write_text("\n".join(archives), encoding="utf-8")
        counts, errors = run("import", [str(archived)])
        if errors or counts.get("rush") != n or counts.get("final") != final_count:
            raise RuntimeError(f"Synthetic fixture import failed: {counts}, {errors}")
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
