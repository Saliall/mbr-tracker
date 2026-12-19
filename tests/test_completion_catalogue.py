"""Reproducer for an import racing the short Final-analysis catalogue snapshot."""
from threading import Event, Thread

import pytest

import database_manager as db
from desktop import run
from tests.fixtures import walk


def test_desktop_import_waits_briefly_for_catalogue_snapshot(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    source=tmp_path/"synthetic.txt"
    source.write_text(walk(10),encoding="utf-8")
    entered=Event()
    release=Event()
    def snapshot():
        with db.session():
            entered.set()
            release.wait(.1)
    thread=Thread(target=snapshot)
    thread.start()
    try:
        assert entered.wait(2)
        assert run("import",[source])==({"rush":1},[])
    finally:
        release.set()
        thread.join()


def test_desktop_still_refuses_a_held_catalogue_without_partial_import(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    source=tmp_path/"synthetic.txt"
    source.write_text(walk(11),encoding="utf-8")
    with db.session():
        with pytest.raises(RuntimeError,match="busy"):
            run("import",[source])
    assert run("status",None)["totals"]=={}


def test_analysis_waits_for_short_desktop_read_lease(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    entered=Event()
    release=Event()
    def overview():
        with db.session():
            entered.set()
            release.wait(.1)
    thread=Thread(target=overview)
    thread.start()
    try:
        assert entered.wait(2)
        assert run("night_review",{})["scanned"]==0
    finally:
        release.set()
        thread.join()
