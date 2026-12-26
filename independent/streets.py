"""Полные игровые последовательности и ручные ожидания в разных срезах."""
from independent.preflop import imported, short
import decision_state
import explorer
import leak_tracker
import night_stats


def action(first):
    return f"""Poker Hand #BR6{int(first)}: Tournament #60{int(first)}, Mystery Battle Royale $1 Hold'em No Limit - Level1({'5/10' if first else '10/20'}(0)) - 2026/01/01 10:0{1 if first else 2}:00
Table '60' 5-max Seat #1 is the button
Seat 1: Hero (500 in chips)
Seat 2: S (500 in chips)
Seat 3: B (500 in chips)
S: posts small blind {5 if first else 10}
B: posts big blind {10 if first else 20}
*** HOLE CARDS ***
""" + ("""Dealt to Hero [As Ad]
Hero: raises 10 to 20
S: calls 15
B: calls 10
*** FLOP *** [Ah 8c 7h]
S: checks
B: checks
Hero: bets 20
S: calls 20
B: raises 40 to 60
Hero: raises 40 to 100
S: folds
B: calls 40
*** TURN *** [Ah 8c 7h] [2s]
B: checks
Hero: bets 65
B: folds
Uncalled bet (65) returned to Hero
Hero collected 280 from pot
*** SUMMARY ***
Total pot 280 | Rake 0""" if first else """Dealt to Hero [Qs]
Hero: raises 20 to 40
S: folds
B: calls 20
*** FLOP *** [Ah 8c 7h]
B: checks
Hero: checks
*** TURN *** [Ah 8c 7h] [2s]
B: bets 20
Hero: folds
Uncalled bet (20) returned to B
B collected 90 from pot
*** SUMMARY ***
Total pot 90 | Rake 0""")


if __name__ == '__main__':
    hands = [action(True),action(False)]
    decision_state.decisions(hands[0])
    c=imported(*hands)
    q={'stage':'rush'}
    report=explorer.explore(c,{**q,'breakdown':True})
    print(report['summary'],report['graph'],report['stats'])
    assert report['summary']['bb100']==report['summary']['evbb100']==700
    assert report['graph'][-1]==[2,14,14] and report['breakdown']['non_showdown'][-1]==14
    assert report['stats']['Flop cbet']==[1,2] and report['stats']['Turn cbet']==[1,1]
    assert report['stats']['Missed Flop cbet']==[1,2] and 'Delayed Turn cbet' not in report['stats']
    assert [tuple(x) for x in c.execute("SELECT hand_id,hits,opps FROM stats WHERE name='B' AND stat='Turn probe'")]==[('BR60',1,1)]
    spec={'mode':'hero','street':1,'relative':'ip','players':'multi'}
    row=explorer.explore(c,{**q,'cbet_analysis':spec})['rows']['third']
    actual=[row[k] for k in ('hands','opportunities','bets','responses','call','raise','fold')]
    assert actual==[1,1,1,2,1,1,0]
    source={'stat':'continuation.hero.call','derived':{'spec':spec,'metric':'call','band':'third'}}
    leak=leak_tracker.counts(c,source,q)[0]
    print('cbet',actual,'leak',leak)
    assert (leak['hits'],leak['opps'],leak['eligible_hands'])==(1,2,1)
    def ids(**options):
        return sorted(x['id'] for x in explorer.explore(c,{**q,'page':True,**options})['rows'])
    assert ids(cbet_filter={**spec,'band':'third','reaction':'raise'})==['BR61']
    matrix=night_stats.detail(c,{**q,'stat':'Flop cbet'})
    assert (matrix['hits'],matrix['opportunities'],matrix['known_opps'])==(1,2,1)
    assert ids(research={'tree':{'v':1,'kind':'not','items':[{'kind':'card','value':'As'}]}})==[]
    research={'pots':'single','post_street':'flop','post_action':'bets','relative':'ip','holding':['AA']}
    assert ids(research=research,bb_from=10,bb_to=10)==['BR61']
    assert explorer.explore(c,{**q,'research':research,'graph_only':True})['summary']['bb100']==1600
    assert ids(research={'post_street':'turn','post_action':'folds','opponent':'BB'})==['BR60']
    c.close()
    c=imported(*hands,short(49))
    sample=explorer.explore(c,q)['summary']
    print('incl fallback',sample,'delta available',ids(research={'delta_min':0}))
    assert sample['unresolved']==1 and sample['missing_numeric']==0
    assert ids(research={'delta_min':0})==ids(ev_min=-999)==['BR60','BR61']
    assert explorer.explore(c,{**q,'popup_results':True,'popup_group':'total'})['rows']['total']['evbb100'] is None
    c.close()
