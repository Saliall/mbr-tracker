"""Integrity and independent canonical-output regression tests, no simulation mocks."""
import unittest, tempfile
from pathlib import Path
import pipeline
class PipelineTests(unittest.TestCase):
    def test_strict_canonical(self):
        raw = b'{"format":"simulation-studio","version":1,"name":"x","objects":[],"seed":9223372036854775807,"gravity":-0.0}'
        scene = pipeline.parse_document(raw)
        self.assertIn(b'9223372036854775807',pipeline.canonical(scene))
        self.assertIn(b'-0.0',pipeline.canonical(scene))
        self.assertEqual(pipeline.canonical(scene),pipeline.canonical(pipeline.parse_document(pipeline.canonical(scene))))
    def test_duplicate_partial(self):
        x=pipeline.parse_document(b'{"format":"simulation-studio","version":1,"name":"x","scenarios":[{"a":1,"a":2},{"a":3}]}')
        self.assertTrue(pipeline.has_duplicate(x["scenarios"][0]))
        self.assertFalse(pipeline.has_duplicate(x["scenarios"][1]))
        self.assertRaises(ValueError,pipeline.canonical,x["scenarios"][0])
    def test_metadata(self):
        rows, errors=pipeline.index_meta({"version":1,"scenarios":[{"index":1,"id":"a","profile":"race","goal":{"type":"finish_line"}},{"index":1,"id":"b"},{"index":2,"id":"ok","profile":"loop","goal":{"type":"loop"}}]},2)
        self.assertIn(1,errors);self.assertEqual(rows[2]["id"],"ok")
    def test_status(self):
        self.assertEqual(pipeline.combine("PASS",[{"status":"REVIEW"}]),"REVIEW")
        self.assertEqual(pipeline.combine("REVIEW",[{"status":"FAIL"}]),"FAIL")
        self.assertEqual(pipeline.combine("PASS",[{"status":"UNTESTED"}]),"REVIEW")
if __name__=="__main__":unittest.main()
