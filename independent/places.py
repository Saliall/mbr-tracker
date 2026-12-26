"""Место выбывшего определено однозначно двумя пережившими его игроками."""
from independent.layers import side
from independent.preflop import imported
import explorer
import sessions_analytics as sessions


def summary(place, cost='$0.90 + $0.10', payout='$2.00', ident=104, buyin='1'):
    suffix = {1:'st',2:'nd',3:'rd'}.get(place,'th')
    return f"""Tournament #{ident}, Mystery Battle Royale ${buyin}, Hold'em No Limit
Buy-in: {cost}
18 Players
Tournament started 2026/01/01 09:59:00
{place}{suffix}: Hero, $0.00
You finished the tournament in {place}{suffix} place.
You received a total of {payout}."""


def bust():
    return (side().replace('Hero','TEMP').replace(' S ', ' Hero ').replace('S:', 'Hero:')
            .replace('TEMP','S').replace('Dealt to S [As Ad]','Dealt to Hero [Ks Kd]'))


if __name__ == '__main__':
    for place in (1,2,3,4):
        c = imported(summary(place)+'\n'+bust())
        ends = dict(c.execute('SELECT name,stack-paid+won FROM players'))
        assert ends == {'Hero':0, 'S':100, 'A':120}
        result = explorer.transitions(c,{})
        group = sessions.chronology(c)[0][0]
        by_session = sessions.detail(c,group)['outcomes']
        print(ends,place, result['placements'],result['metrics']['wins_rate'], by_session['mean_place'])
        assert result['placements']==({place:1} if place<=3 else {})
        assert by_session['mean_place']==(place if place<=3 else None)
        c.close()
