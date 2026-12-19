"""Resumable review; all archives and assumptions are synthetic."""
from pathlib import Path
import subprocess
import sys

import pytest

from desktop import run
from tests.test_night_analyzer import river

ROOT=Path(__file__).resolve().parents[1]


def fixture(tmp_path, monkeypatch, n=120):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    p=tmp_path/"archive.txt"
    p.write_text("\n".join(river().replace("#BR9:",f"#BR{i}:") for i in range(1,n+1)),encoding="utf-8")
    assert run("import",[p])[0]=={"final":n}
    return p


def test_resume_after_process_exit_and_verifies_global_page(tmp_path, monkeypatch):
    fixture(tmp_path,monkeypatch)
    crashed=subprocess.run([sys.executable,"-c",'''
import os
from desktop import run
def exit_after_first_page(event):
 if event.get("bulk_scanned",0)>0:
  os._exit(87)
run("night_bulk",{},report=exit_after_first_page)
'''],cwd=ROOT,timeout=30,capture_output=True)
    assert crashed.returncode==87,crashed.stderr
    old=run("night_bulk_list",{})[0]
    assert 0<old["scanned"]<120 and not old["done"]
    result=run("night_bulk",{})
    assert result["job"]==old["job"] and result["scanned"]==result["candidates"]==120 and result["scored"]==0 and result["done"]
    pages=[run("night_bulk_page",dict(job=result["job"],offset=i,receipt=result["receipt"]))["items"] for i in (0,50,100)]
    assert len({(r["id"],r["index"]) for page in pages for r in page})==120
    assert all(r["loss_usd"] is None for page in pages for r in page)


def test_archive_change_and_rule_change_never_reuse_job(tmp_path,monkeypatch):
    source=fixture(tmp_path,monkeypatch,3)
    rules=dict(room="Synthetic PokerOK",payouts=[4,3,2],outcomes=[[.5,.75],[2.5,.25]])
    options=dict(range="KsKd",assumed=True,complete=True,profile=rules)
    one=run("night_bulk",options)
    assert one["scored"]==3
    assert all(r["classification"]=="scored" for r in run("night_bulk_page",dict(job=one["job"],receipt=one["receipt"]))["items"])
    two=run("night_bulk",{**options,"range":"9h9d"})
    assert one["job"]!=two["job"]
    three=run("night_bulk",{**options,"profile":dict(rules,outcomes=[[0,.5],[3,.5]])})
    assert three["job"] not in (one["job"],two["job"])
    alt=run("database",dict(action="create",name="Same IDs"))
    run("database",dict(action="switch",key=alt))
    run("import",[source])
    with pytest.raises(ValueError,match="archive"):
        run("night_bulk_page",dict(job=one["job"],receipt=one["receipt"]))
    assert run("night_bulk",options)["job"]!=one["job"]
    run("database",dict(action="switch",key=1))
    added=tmp_path/"added.txt"
    added.write_text(river().replace("#BR9:","#BR101:"),encoding="utf-8")
    run("import",[added])
    with pytest.raises(ValueError,match="archive"):
        run("night_bulk_page",dict(job=one["job"],receipt=one["receipt"]))
    newer=run("night_bulk",options)
    assert newer["job"]!=one["job"] and newer["scored"]==4


def test_pause_between_durable_batches(tmp_path,monkeypatch):
    fixture(tmp_path,monkeypatch,90)
    state={"stop":False}
    def progress(event):
        if event.get("bulk_scanned",0):
            state["stop"]=True
    with pytest.raises(ValueError,match="Cancelled"):
        run("night_bulk",{},report=progress,cancelled=lambda:state["stop"])
    resumed=run("night_bulk",{})
    assert resumed["done"] and resumed["candidates"]==90


def test_scored_order_is_global_and_not_limited_to_twenty(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    p=tmp_path/"archive.txt"
    fold=river().replace("Hero: calls 180 and is all-in",
                        "Hero: folds\nUncalled bet (180) returned to V").replace(
        "Hero collected 400","V collected 40").replace("Total pot 400","Total pot 40")
    p.write_text("\n".join((fold if i%2 else river()).replace("#BR9:",f"#BR{i}:")
                           for i in range(1,111)),encoding="utf-8")
    assert run("import",[p])[0]=={"final":110}
    config=dict(room="Synthetic",payouts=[4,3,2],outcomes=[[1,1]])
    result=run("night_bulk",dict(range="KsKd",assumed=True,complete=True,profile=config))
    assert result["scored"]==110
    pages=[run("night_bulk_page",dict(job=result["job"],offset=i,receipt=result["receipt"]))["items"] for i in (0,50,100)]
    values=[row["loss_usd"] for page in pages for row in page]
    assert len(values)==110 and values==sorted(values,reverse=True)
    assert values[0]>0 and values[-1]==0
