"""Ошибка классификации при свободном месте дилера в 5-max."""
from independent.preflop import imported
import decision_state
import explorer


def hand(button):
    return f"""Poker Hand #BR82{button}: Tournament #103, Mystery Battle Royale $1 Hold'em No Limit - Level1(5/10(0)) - 2026/01/01 10:02:00
Table '103' 5-max Seat #{button} is the button
Seat 1: B (200 in chips)
Seat 2: Hero (200 in chips)
Seat 3: C (200 in chips)
Seat 5: S (200 in chips)
S: posts small blind 5
B: posts big blind 10
*** HOLE CARDS ***
Dealt to Hero [As Ad]
Hero: raises 10 to 20
C: folds
S: folds
B: folds
Uncalled bet (10) returned to Hero
Hero collected 25 from pot
*** SUMMARY ***
Total pot 25 | Rake 0"""


if __name__ == '__main__':
    for button in (3,4):
        raw = hand(button)
        c = imported(raw)
        pos = decision_state.decisions(raw)[0]['players']['Hero']['position']
        db = dict(c.execute('SELECT name,position FROM players'))
        profile = explorer.explore(c,dict(stage='rush',profile_only=True))
        print(button,pos,db,profile['stats']['Steal'],profile['summary']['bb100'])
        assert pos == ('CO' if button == 3 else 'HJ')
        assert db['Hero'] == 'CO' and db['C'] == 'BTN'
        assert profile['stats']['Steal'] == [1,1]
        c.close()
