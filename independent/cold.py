"""Последний лимпер может ответить, но не покрывает прибавку. Порог 100/101."""
from independent.preflop import imported
import decision_state
import explorer
import night_stats
from independent.oracles import rawhh, postfreeze


def cold(size,limper,as_bb=False):
    a,b=('Small','Hero') if as_bb else ('Hero','Big')
    cards='Js Jd' if as_bb else 'As Ad'
    return f"""Poker Hand #BR7{size}{limper}: Tournament #107, Mystery Battle Royale $1 Hold'em No Limit - Level1(5/10(0)) - 2026/01/01 10:07:00
Table '107' {size}-max Seat #2 is the button
Seat 1: C ({limper} in chips)
Seat 2: A (100 in chips)
Seat 3: {a} (70 in chips)
Seat 4: {b} (200 in chips)
{a}: posts small blind 5
{b}: posts big blind 10
*** HOLE CARDS ***
Dealt to Hero [{cards}]
C: calls 10
A: raises 90 to 100 and is all-in
{a}: calls 65 and is all-in
{b}: raises 90 to 190
C: folds
Uncalled bet (90) returned to {b}
*** FLOP *** [Ah Ac 2d]
*** TURN *** [Ah Ac 2d] [7s]
*** RIVER *** [Ah Ac 2d 7s] [9h]
*** SHOWDOWN ***
{a}: shows [As Ad]
A: shows [Kd Kc]
{b}: shows [Js Jd]
{a} collected 220 from pot
A collected 60 from pot
*** SUMMARY ***
Total pot 280 | Rake 0"""


if __name__ == '__main__':
    for size,stage in ((5,'rush'),(9,'final')):
        for cap in (100,101):
            raw=cold(size,cap)
            sb=decision_state.decisions(raw)[0]
            bb=decision_state.decisions(cold(size,cap,True))[0]
            assert sb['call']==65 and bb['min_to']==190 and bb['can_raise']
            c=imported(raw)
            ledger={(n,k):(h,o) for n,k,h,o in c.execute("SELECT name,stat,hits,opps FROM stats")}
            p=explorer.explore(c,dict(stage=stage,profile_only=True))['stats']
            matrix=night_stats.detail(c,dict(stage=stage,stat='Cold call'))
            ids=explorer.explore(c,dict(stage=stage,research={'pre_event':'cold_call'},page=True))['count']
            old=postfreeze(rawhh.parse(raw)).get(('Hero','Cold call'))
            print(stage,cap,bb['legal'],ledger['Big','Squeeze'],p['Call vs open'],
                  p.get('Cold call'),matrix['opportunities'],ids,'III',old)
            assert ledger['Big','3bet']==ledger['Big','Squeeze']==(1,1)
            assert p['Call vs open']==[1,1] and p.get('Cold call')==old==([1,1] if cap==101 else None)
            assert ids==matrix['opportunities']==int(cap==101)
            c.close()
