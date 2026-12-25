"""Run with `python -m unittest discover -s audit3/compare`. No product or corpus."""
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from auditio import gzwrite,freeze
from diff import Ledger,stat_diff,exact_ids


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
    def test_gates_are_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'gate';p.write_text(json.dumps({'status':'PENDING'}));self.assertRaises(ValueError,freeze,p,Path(d))

if __name__=='__main__':unittest.main()
