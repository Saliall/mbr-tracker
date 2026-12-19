"""Diagnostic files must be bounded and must not contain logged private inputs."""
import json

import pytest

from diagnostics import Diagnostics


def test_diagnostics_rotates_and_exports_only_controlled_fields(tmp_path):
    logs=Diagnostics(tmp_path,"0.3.0-alpha.3","mbr-final-0.3.0-a2",size=500)
    for i in range(50):
        logs.record(command="report",request=i,error="not permitted PII private hand BR1234 and range AKs",queued=.05,backend=.3)
    files=list(tmp_path.glob("tracker.log*"))
    assert 1<len(files)<=4 and all(f.stat().st_size<=750 for f in files)
    data=logs.snapshot()
    rendered=json.dumps(data)
    assert "private" not in rendered and "BR1234" not in rendered and "AKs" not in rendered
    assert {e["status"] for e in data["events"]}=={"failed"}
    out=tmp_path/"developer.json"
    logs.export(out)
    assert json.loads(out.read_text())["format"]==1
    with pytest.raises(FileExistsError):
        logs.export(out)
    assert out.exists()


def test_unwritable_diagnostics_are_non_fatal(tmp_path):
    blocked=tmp_path/"not-directory"
    blocked.write_text("test bytes")
    logs=Diagnostics(blocked,"version","model")
    logs.record(command="import",request=1,error="cannot read database",queued=0,backend=0)
    assert logs.snapshot()["available"] is False
    assert blocked.read_text()=="test bytes"


def test_export_filters_tampered_records(tmp_path):
    logs=Diagnostics(tmp_path,"dev","model")
    (tmp_path/"tracker.log").write_text(json.dumps({"command":"unapproved player name","password":"hush"})+"\n",encoding="utf-8")
    assert logs.snapshot()["events"]==[]
