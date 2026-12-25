"""One local, fictional second archive for the native same-ID test. Never prints private cards or IDs.
Requires an explicitly marked disposable profile. Keeps Main intact; no files leave the computer."""
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path
from native_gate import raw_sample

if __name__=="__main__":
    root=Path(os.environ["LOCALAPPDATA"])
    if not (root/".audit2-disposable").is_file():sys.exit("Refusing to modify an unmarked profile")
    import database_manager as d
    import desktop
    from tests.test_decision_state import archive
    src=Path(sys.argv[1]);needle=raw_sample(src)[0]; cards="[2c 2d]"
    with zipfile.ZipFile(src) as z:
        for i in z.infolist():
            if not i.filename.lower().endswith(".txt"):continue
            t=z.read(i).decode("utf-8-sig",errors="replace")
            if "Poker Hand #"+needle+":" in t:
                raw=t.split("Poker Hand #"+needle+":",1)[1].split("Poker Hand #",1)[0]
                tokens=re.search(r"Dealt to Hero (\[[^\]]+\])",raw)
                if tokens and tokens[1]==cards:cards="[3c 3d]"
                break
    with d.session() as m:
        original=m.get()["id"]
        if m.get()["name"]!="Main":sys.exit("Expected active Main archive")
        key=m.create("Audit two alternate")
        m.switch(key)
    try:
        # Same ID, different complete source text and unmistakable Hero cards.
        raw=archive(dict.fromkeys(["Hero","Small","Big","Early","Middle"],600),
                    "Early: folds\nMiddle: folds\nHero: folds\nSmall: folds\nUncalled bet (10) returned to Big",
                    20,winner="Big",size=5,hero=cards).replace("#BR9:",f"#{needle}:")
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/"fiction.txt";f.write_text(raw)
            counts,errs=desktop.run("import",[f]);assert counts.get("rush")==1 and not errs
    finally:
        with d.session() as m:m.switch(original)
    print(cards)  # fictional control only, never the source cards
