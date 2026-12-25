"""Run with `python -m unittest discover -s audit3/compare`. No product or corpus."""
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from auditio import gzwrite,freeze,jsonl
from diff import Ledger,stat_diff,exact_ids,math_diff
from filter_adapter import req,NotExposed


class ComparatorTests(unittest.TestCase):
    def test_equal_aggregate_not_equal_rows(self):
        with tempfile.TemporaryDirectory() as t:
            t=Path(t)
            for name,ids in [('e',['a','b']),('a',['b','a'])]:
                with gzwrite(t/name) as f:
                    w=csv.writer(f);w.writerow(['hand_id','player','metric','hits','opportunities']);w.writerows([(ids[0],'P','RFI',1,1),(ids[1],'P','RFI',0,1)])
            ledger=Ledger(io.StringIO());stat_diff(t/'e',t/'a',ledger,t)
            self.assertEqual({'stat:RFI':2},ledger.counts);self.assertEqual(1,ledger.checked['stat-aggregate'])
    def test_equal_cardinality_or_sort(self):
        l=Ledger(io.StringIO());exact_ids(l,'a',['1','2'],['2','3']);self.assertEqual(l.counts['id-membership'],1)
        l=Ledger(io.StringIO());exact_ids(l,'a',['1','2'],['2','1']);self.assertEqual(l.counts,{'id-order':1})
    def test_numeric_unknown_not_zero(self):
        l=Ledger(io.StringIO());l.num('ev',1,None,0);l.num('ev',2,'1/3',1/3);l.num('ev',3,35,35.00001)
        self.assertEqual(l.counts,{'ev':2})
    def test_action_and_flow_independently_addressable(self):
        with tempfile.TemporaryDirectory() as d:
            t=Path(d);e=dict(id='h1',tournament='t',stage='Final',dt='2000/01/01 00:00:00',bb=20,net=10,net_bb='1/2',ev_net='10',ev_bb='1/2',pot=20,paid=10,collected=20,refund=3,players={'Hero':[20,13,3,10,20],'X':[20,10,0,10,0]})
            a=dict(id='h1',tournament='t',stage='final',played=e['dt'],bb=20,net=10,ev=10.0,ev_status='actual',actions=json.dumps([[0,'Hero','return',3]]));h=dict(hand_id='h1',name='Hero',stack=20,paid=10,won=20);x=dict(hand_id='h1',name='X',stack=20,paid=10,won=0)
            jsonl(t/'e',[e]);jsonl(t/'a',[a]);jsonl(t/'p',[h,x]);l=Ledger(io.StringIO());math_diff(t/'e',t/'a',t/'p',l);self.assertEqual(l.counts,{})
            jsonl(t/'p2',[h,dict(x,won=1)]);l=Ledger(io.StringIO());math_diff(t/'e',t/'a',t/'p2',l);self.assertEqual(l.counts,{'player:collected':1})
    def test_unsupported_is_not_empty_and_cross_is_not_union(self):
        self.assertRaises(NotExposed,req,['no_such_operation','eq',1],'rush','played:asc')
        tree={'and':[['stage','eq','Final'],['position','eq','BB'],['effective_bb','ge',10],['effective_bb','lt',20]]}
        self.assertIsNone(req(tree,'rush','played:asc'));p=req(tree,'final','played:asc');self.assertEqual((p['position'],p['min_bb'],p['max_bb']),('BB',10,20))
    def test_gates_are_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'gate';p.write_text(json.dumps({'status':'PENDING'}));self.assertRaises(ValueError,freeze,p,Path(d))

if __name__=='__main__':unittest.main()
