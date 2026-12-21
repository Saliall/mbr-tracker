"""Narrow profile queries preserve observed counts and the unchanged graph path."""
from contextlib import closing

import pytest

from explorer import explore
import store
from tools.representative import synthetic


@pytest.mark.parametrize("stage",["rush","final"])
def test_profile_summary_is_exactly_same_scope_without_chart(tmp_path,stage):
    source=tmp_path/"mixed.txt"
    source.write_text("\n".join(synthetic(i,"mixed") for i in range(1,151)),encoding="utf-8")
    with closing(store.connect(tmp_path/"mixed.sqlite3")) as c:
        assert not store.import_paths(c,[source])[1]
        for filters in ({},{"buyin":"1"},{"date_to":"2026/06/01"},{"chosen":["BB"]},{"chosen":["missing"]}):
            f=dict(filters,stage=stage)
            full=explore(c,f)
            slim=explore(c,dict(f,profile_only=True))
            assert slim["rates_ready"] == bool(full["graph"] and full["n"])
            assert not slim["graph"] and not slim["lines"]
            for key in ("positions","stats","n"):
                assert slim[key] == full[key]
            assert slim["summary"] == pytest.approx(full["summary"])


def test_profile_marks_incomplete_data_without_inventing_rates(tmp_path):
    source=tmp_path/"missing.txt"
    source.write_text(synthetic(1,"mixed"),encoding="utf-8")
    with closing(store.connect(tmp_path/"mixed.sqlite3")) as c:
        assert not store.import_paths(c,[source])[1]
        with c:
            c.execute("UPDATE hands SET ev=NULL")
        result=explore(c,dict(stage="rush",profile_only=True))
        assert result["n"] == 1
        assert result["summary"]["ev"] is None
        assert result["summary"]["evbb100"] is None
        assert not result["rates_ready"]
        assert result["summary"]["bb100"] is not None


def test_desktop_shell_never_runs_unused_full_reports(tmp_path,monkeypatch):
    from desktop import run
    import final_tables

    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    source=tmp_path/"fixture.txt"
    source.write_text("\n".join(synthetic(i,"mixed") for i in range(1,21)),encoding="utf-8")
    assert not run("import",[source])[1]
    expected=run("report",dict(buyin="1"))
    def forbidden(*args,**kwargs):
        raise AssertionError("Desktop shell must not run a full dashboard report")
    monkeypatch.setattr(final_tables,"report",forbidden)
    monkeypatch.setattr(store,"report",forbidden)
    actual=run("report",dict(buyin="1",ui_shell=True))
    assert {k:v for k,v in expected.items() if k not in ("final","summary","stats","graph","volume")} == actual
