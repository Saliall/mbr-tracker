from contextlib import closing
import zipfile

import store
from explorer import explore
from tests.fixtures import walk
from tests.test_financial import summary


def build_session_fixture(path):
    def hand(i, tournament, stamp, final=False):
        text = walk(i).replace('Tournament #1,', f'Tournament #{tournament},').replace(
            '2026/01/01 00:00:00', stamp)
        return text.replace('5-max','9-max') if final else text
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('hands.txt', '\n'.join([
            hand(1,1,'2026/01/01 23:41:00'),
            hand(2,2,'2026/01/02 00:11:00'),
            hand(3,3,'2026/01/02 00:41:00'),
            hand(4,4,'2026/01/02 01:05:00'),
            hand(5,1,'2026/01/02 01:10:00',True),
        ]))
        for ident, stamp, payout, place in [
            (1,'2026/01/01 23:40:00','$3','2nd'),
            (2,'2026/01/02 00:10:00','$0','10th'),
            (3,'2026/01/02 00:40:01','$4','1st'),
            (4,'2026/01/02 01:00:00','$0','10th'),
        ]:
            text=summary(ident,payout=payout,date=stamp).replace('10th',place)
            archive.writestr(f'{ident}.txt',text)


def test_session_chronology_exact_threshold_and_id_scope(tmp_path):
    p=tmp_path/'session.zip'
    build_session_fixture(p)
    with closing(store.connect(tmp_path/'a.db')) as c:
        counts,errors=store.import_paths(c,[p])
        assert not errors and counts=={'rush':4,'final':1}
        index=explore(c,{'sessions':True,'session_gap':30})
        assert [x['id'] for x in index['sessions']]==['3','1']
        newer,older=index['sessions']
        assert older['start']=='2026/01/01 23:40:00'
        assert older['end']=='2026/01/02 01:10:00'
        assert older['duration']==5400 and older['timing_complete']
        assert older['tournaments']==2 and older['hands']==3
        assert newer['duration']==1499 and newer['tournaments']==2
        assert len(explore(c,{'sessions':True,'session_gap':31})['sessions'])==1
        assert len(explore(c,{'sessions':True,'session_gap':29})['sessions'])==3
        assert explore(c,{'sessions':True,'session_gap':30,'stage':'final','position':'BB','date_from':'2029/01/01'})==index
        request={'session_id':'1','session_gap':30}
        d=explore(c,{**request,'session_detail':True})
        assert d['finance']['total']['profit']==100
        assert d['finance']['total']['roi']==50 and d['finance']['graph']==[[0,0],[1,200],[2,100]]
        assert d['profit_hour']==100/1.5 and d['tournaments_hour']==2/1.5
        assert d['outcomes']['mean_place']==6 and d['outcomes']['top3_rate']==50
        for stage,ids in [('rush',{'BR1','BR2'}),('final',{'BR5'})]:
            rows=explore(c,{**request,'stage':stage,'page':True})
            assert {r['id'] for r in rows['rows']}==ids
            graph=explore(c,{**request,'stage':stage,'breakdown':True})
            assert graph['n']==len(ids) and graph['graph'][0]==[0,0,0]
            args=sorted(ids); slots=','.join('?' for _ in args)
            expected={r[0]:[r[1],r[2]] for r in c.execute(
                f"SELECT stat,sum(hits),sum(opps) FROM stats WHERE name='Hero' AND hand_id IN ({slots}) GROUP BY stat HAVING sum(opps)>0",args)}
            assert graph['stats']==expected
            assert explore(c,{**request,'stage':stage,'financial':True})==d['finance']


def test_missing_time_and_summary_only_do_not_invent_duration(tmp_path):
    p=tmp_path/'hand.txt'
    p.write_text(walk(7),encoding='utf-8')
    s=tmp_path/'summary.txt'
    s.write_text(summary(2,date='2026/01/01 00:15:00',payout='$3'),encoding='utf-8')
    with closing(store.connect(tmp_path/'b.db')) as c:
        store.import_paths(c,[p,s])
        index=explore(c,{'sessions':True})
        group=index['sessions'][0]
        assert group['tournaments']==2 and group['hands']==1
        assert not group['start_confirmed'] and not group['timing_complete']
        assert group['duration'] is None
        d=explore(c,{'session_id':group['id'],'session_detail':True})
        assert d['profit_hour'] is None and d['tournaments_hour'] is None
        assert d['finance']['total']['profit']==200 and d['finance']['known']==2
        c.execute("UPDATE hands SET played=NULL")
        index=explore(c,{'sessions':True})
        assert index['unassigned']==1 and index['sessions'][0]['tournaments']==1
        assert index['sessions'][0]['end'] is None and index['sessions'][0]['duration'] is None


def test_session_matrix_uses_same_membership_as_opportunity_history(tmp_path):
    from night_stats import detail

    archive = tmp_path / "session.zip"
    build_session_fixture(archive)
    with closing(store.connect(":memory:")) as c:
        assert not store.import_paths(c, [archive])[1]
        q = dict(stage="rush", session_id="1", session_gap=30, stat="@sample")
        hands = explore(c, dict(stage="rush", session_id="1", session_gap=30, page=True))
        assert detail(c, q)["seen"] == hands["count"] == 2
        assert detail(c, dict(q, session_gap=31))["seen"] == 4
        assert detail(c, dict(q, stage="final"))["seen"] == 1
