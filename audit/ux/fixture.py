"""Public synthetic QA archive: recurring production test fixture plus explicit controls.
No private hands, identities or tournament IDs. Provide a path outside the repo.
"""
import sys
import zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tools.uiux_workstation_sample import build
from tests.test_decision_state import archive

def create(path):
    build(path,tournaments=24)
    hands=[]
    players=dict.fromkeys(('Hero','Small','Big','Early','Middle'),500)
    for i,flop in enumerate(("Big: checks\nHero: bets 40\nBig: folds\nUncalled bet (40) returned to Hero",
                             "Big: checks\nHero: checks\n*** TURN *** [2s 4h 7d] [9s]\nBig: bets 20\nHero: folds\nUncalled bet (20) returned to Big")):
        play="Early: folds\nMiddle: folds\nHero: raises 20 to 40\nSmall: folds\nBig: calls 20\n*** FLOP *** [2s 4h 7d]\n"+flop
        hands.append(archive(players,play,90,winner="Hero" if i==0 else "Big",size=5).replace("#BR9:",f"#BR77000{i}:").replace("#77,","#77120,"))
    # Hero at BB calls a non-closing first raise (not a shove), and directly
    # calls an all-in raise with all other opponents already folded.
    bb=dict.fromkeys(('Button','Small','Hero','Early','Middle'),500)
    street="*** FLOP *** [2s 4h 7d]"
    lines=["Early: raises 20 to 40\nMiddle: folds\nButton: folds\nSmall: folds\nHero: calls 20\n"+street+"\nHero: bets 40\nEarly: folds\nUncalled bet (40) returned to Hero",
           "Early: raises 480 to 500 and is all-in\nMiddle: folds\nButton: folds\nSmall: folds\nHero: calls 480 and is all-in\n"+street+"\n*** TURN *** [2s 4h 7d] [9s]\n*** RIVER *** [2s 4h 7d 9s] [Qc]\n*** SHOWDOWN ***\nEarly: shows [Kh Kd]\nHero: shows [As Ad]"]
    for i,actions in enumerate(lines):
        hands.append(archive(bb,actions,[90,1010][i],size=5).replace("#BR9:",f"#BR77001{i}:").replace("#77,","#77120,"))
    with zipfile.ZipFile(path,"a",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("ux-local-street-controls.txt","\n\n".join(hands))
if __name__=="__main__":
    create(Path(sys.argv[1]))
