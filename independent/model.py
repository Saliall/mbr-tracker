"""Final. Сравнение chip EV, ICM и выплаты баунти на трёх точных комбинациях."""
from math import isclose
from independent.preflop import imported
from night_review import fetch_page, review

RAW="""Poker Hand #BR910: Tournament #109, Mystery Battle Royale $1 Hold'em No Limit - Level1(5/10(0)) - 2026/01/01 10:09:00
Table '109' 9-max Seat #1 is the button
Seat 1: A (100 in chips)
Seat 2: Hero (100 in chips)
A: posts small blind 5
Hero: posts big blind 10
*** HOLE CARDS ***
Dealt to Hero [As 3s]
A: calls 5
Hero: checks
*** FLOP *** [Ah Ad 7c]
Hero: checks
A: checks
*** TURN *** [Ah Ad 7c] [7s]
Hero: checks
A: checks
*** RIVER *** [Ah Ad 7c 7s] [2c]
Hero: checks
A: bets 90 and is all-in
Hero: calls 90 and is all-in
*** SHOWDOWN ***
A: shows [Kh Kd]
Hero: shows [As 3s]
Hero collected 200 from pot
*** SUMMARY ***
Total pot 200 | Rake 0"""

if __name__ == '__main__':
    config=dict(complete=True,assumed=True,range='KhKd:50 7h7d:25 Ac4h:25 AsKs:100',
                profile=dict(room='Synthetic',payouts=[4,3],outcomes=[[0,.5],[2,.5]]))
    for raw,net in ((RAW,100),(RAW.replace('[Kh Kd]','[7h 7d]').replace('Hero collected','A collected'),-100)):
        c=imported(raw)
        assert tuple(c.execute('SELECT net,ev,ev_status FROM hands').fetchone())==(net,net,'river')
        result=review(fetch_page(c,config,database_id=1),config)['items'][0]['analysis']
        row=result['models'][0]
        print(net,result['pot_odds'],row['equity'],row['call']['chip_ev'],row['delta']['monetary_usd'])
        assert row['equity']['method']=='exact' and row['equity']['iterations']==3
        assert row['equity']['equity']==.625 and result['pot_odds']==.45
        assert isclose(result['initial_icm_usd'],3.5)
        for key,expected in [('chip_ev',25),('icm_usd',3.625),('immediate_usd',.5),('monetary_usd',4.125)]:
            assert isclose(row['call'][key],expected)
        assert isclose(row['fold']['monetary_usd'],3.45)
        assert isclose(row['delta']['monetary_usd'],.675)
        c.close()
