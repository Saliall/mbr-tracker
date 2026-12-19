import io
import json
import urllib.error

import pytest

import core
import ev
import store
import updater
from tests.fixtures import allin, walk


@pytest.mark.parametrize('raw', [
    walk().replace('UTG: folds','UTG: checks\nUTG: folds'),
    walk().replace('Hero collected','UTG collected'),
    walk().replace('CO: folds','CO: calls 0'),
    walk().replace('Seat 2:', 'Seat 1:'),
    allin().replace('2c 3c','2c 2c',1),
    allin().replace('4d','4h',1),
    allin().replace('Ks Kd','As Kd'),
    allin().replace('raises 20 to 40','raises 10 to 30').replace('raises 56','raises 66').replace('calls 56','calls 66'),
    allin().replace('raises 20 to 40','raises 21 to 40'),
])
def test_reject_corrupt(raw):
    with pytest.raises(ValueError):
        core.parse(raw)


def test_import_continues(tmp_path):
    p = tmp_path/'hands.txt'
    p.write_text(allin().replace('raises 20 to 40','raises 20') + walk(2))
    z = tmp_path/'broken.zip'
    z.write_bytes(b'bad')
    c = store.connect(':memory:')
    try:
        assert store.import_paths(c,[z,p])[0] == {'rush':1,'errors':2}
    finally:
        c.close()


def test_case_damaged_header(tmp_path):
    p = tmp_path/'input.txt'
    p.write_text(walk().replace('#BR','#Br')+walk(2))
    c = store.connect(':memory:')
    try:
        assert store.import_paths(c,[p])[0] == {'rush':1,'errors':1}
    finally:
        c.close()


def test_forced_fold():
    raw = walk().replace('SB (2004','SB (12').replace('small blind 10','small blind 8').replace('collected 50','collected 48').replace('Total pot 50','Total pot 48')
    h=core.parse(raw)
    assert h.players['SB'].folded
    assert 'VPIP' not in h.players['SB'].stats


def test_short_bb_call():
    raw = walk().replace('Hero (2004','Hero (16').replace('big blind 20','big blind 12')
    raw = raw.replace('SB: folds','SB: calls 2\nSB: shows [Ks Kd]\n*** FLOP *** [2c 3c 4d]\n*** TURN *** [2c 3c 4d] [7s]\n*** RIVER *** [2c 3c 4d 7s] [9h]')
    h=core.parse(raw.replace('collected 50','collected 44').replace('Total pot 50','Total pot 44'))
    assert h.hero.paid==16
    assert h.players['SB'].paid==16


def test_push_without_suffix():
    assert core.parse(allin().replace(' and is all-in','')).hero.stats['Push']==(1,1)


def test_native_amount_limit():
    h=core.parse(allin())
    with pytest.raises(ValueError):
        ev.payout([h.hero,h.players['UTG']],h.board,[3],[4294967297])


def test_suit_orbits():
    ps=[core.Player(i,100,cards=tuple(s.split())) for i,s in enumerate(['As Ad','Ks Kd'])]
    assert ev.payout(ps,(),[3],[242]) == pytest.approx(199.9805992393874,abs=1e-10)
    ps.append(core.Player(2,100,cards=('Qs','Qd')))
    assert ev.payout(ps,(),[7,3],[150,112]) == pytest.approx(193.5846723773923,abs=1e-8)


def test_static_update(monkeypatch):
    calls=[]
    def get(url):
        calls.append(url)
        if url.endswith('update.json'):
            return io.BytesIO(json.dumps({'tag':'v0.1.0-alpha.2.1'}).encode())
        return io.BytesIO(b'a'*64)
    monkeypatch.setattr(updater,'get',get)
    result=updater.check('0.1.0-alpha.2')
    assert result['tag_name']=='v0.1.0-alpha.2.1'
    assert all('api.github.com' not in u for u in calls)
    assert updater.check('0.1.0-alpha.2.1') is None
    assert updater.version('0.1.0-alpha.2')<updater.version('0.1.0-alpha.2.1')<updater.version('0.1.0-alpha.3')


def test_unpublished_update(monkeypatch):
    def get(url):
        if url.endswith('update.json'):
            return io.BytesIO(b'{"tag":"v0.1.0-alpha.2.1"}')
        raise urllib.error.HTTPError(url,404,'Not Found',{},None)
    monkeypatch.setattr(updater,'get',get)
    assert updater.check('0.1.0-alpha.2') is None


def test_single_exposed_card_and_known_hero():
    raw=allin().replace('Hero: shows [As Ad]','Hero: shows [As]').replace('CO: folds','CO: folds\nCO: shows [Qh]')
    h=core.parse(raw)
    assert h.hero.cards==('As','Ad')
    assert h.players['CO'].cards==('Qh',)


def test_nominal_short_bb_call_and_return():
    # BB all-in below the nominal blind; the room may log a nominal
    # completion followed by a refund, not only the effective call.
    raw=walk().replace('Hero (2004','Hero (16').replace('big blind 20','big blind 12')
    raw=raw.replace('SB: folds','SB: calls 10\nUncalled bet (8) returned to SB\nSB: shows [Ks Kd]\n*** FLOP *** [2c 3c 4d]\n*** TURN *** [2c 3c 4d] [7s]\n*** RIVER *** [2c 3c 4d 7s] [9h]')
    h=core.parse(raw.replace('collected 50','collected 44').replace('Total pot 50','Total pot 44'))
    assert h.hero.paid==h.players['SB'].paid==16
