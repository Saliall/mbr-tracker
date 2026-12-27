import hashlib
from io import BytesIO

import pytest

import ui_updates as u


def release(version="0.3.0-alpha.13", prerelease=True, name=u.EXE):
    return {"draft": False, "prerelease": prerelease, "tag_name": "mbr-ui-v"+version,
            "body": "notes", "assets": [{"name": name, "size": 6, "state": "uploaded",
                "digest": "sha256:"+hashlib.sha256(b'MZtest').hexdigest(),
                "browser_download_url": f"https://github.com/{u.REPO}/releases/download/mbr-ui-v{version}/{name}"}]}


def test_select_is_numeric_and_only_from_pinned_channel():
    rows = [release("0.3.0-alpha.9"), release("0.4.0-beta.1"), release("9.0.0", False),
            release("0.3.0-alpha.100"), release()]
    assert u.select_release(rows, "0.3.0-alpha.12").version == "0.3.0-alpha.100"
    assert u.select_release(rows[:3], "0.3.0-alpha.12") is None


def test_rejects_untrusted_url_and_missing_digest():
    for key, value in [("browser_download_url", "https://example.net/fake.exe"), ("digest", None), ("size", -6)]:
        row=release()
        row["assets"][0][key]=value
        assert u.select_release([row], "0.3.0-alpha.12") is None


def test_download_fails_closed_and_can_retry(tmp_path):
    depot=tmp_path/"updates"
    event=[]
    r=u.select_release([release()], "0.3.0-alpha.12")
    for data in (b'MZtes', b'MZfake', b'MZtesting', b'PKtest'):
        with pytest.raises(u.UpdateError):
            u.download(r, depot, event.append, opener=lambda _: BytesIO(data))
        assert not list(depot.glob('*'))
    with pytest.raises(u.UpdateError):
        u.download(r, depot, event.append, opener=lambda _: BytesIO(b'MZtest'), cancelled=lambda: True)
    ready=u.download(r, depot, event.append, opener=lambda _: BytesIO(b'MZtest'))
    assert ready.read_bytes()==b'MZtest'
    assert event[-1]=={"received":6,"total":6}


def test_offline_never_disables_local_use():
    def unavailable(_):
        raise OSError("network")
    with pytest.raises(u.UpdateError):
        u.check("0.3.0-alpha.12", opener=unavailable)
    assert u.check("0.3.0-alpha.12", opener=lambda _: BytesIO(b'[]')) is None


def test_prepare_can_never_start_with_an_active_writer(tmp_path):
    from ui_install import assert_idle
    with pytest.raises(u.UpdateError, match="busy"):
        assert_idle({"queued":1, "running":0}, {"queued":0,"running":0})
    with pytest.raises(u.UpdateError, match="busy"):
        assert_idle({"queued":0,"running":0}, {"queued":0,"running":1})
    assert_idle({"queued":0,"running":0}, {"queued":0,"running":0})


def test_replace_confirms_or_restores_exact_previous_image(tmp_path):
    from ui_install import area_for, prepare, run_transaction, read_json
    exe=tmp_path/u.EXE
    exe.write_bytes(b"MZold")
    work=area_for(exe)
    work.mkdir()
    new=work/"new-download.exe"
    new.write_bytes(b"MZnext")
    prepare(exe,new,"0.3.0-alpha.12","0.3.0-alpha.13",u.file_digest(new))
    def ready(target,version,token):
        assert target.read_bytes()==b"MZnext"
        assert version=="0.3.0-alpha.13" and token
        return True
    assert run_transaction(work,ready)
    assert exe.read_bytes()==b"MZnext"
    assert (work/"previous.exe").read_bytes()==b"MZold"
    assert read_json(work/"result.json")["state"]=="installed"

    new.write_bytes(b"MZbroken")
    prepare(exe,new,"0.3.0-alpha.13","0.3.0-alpha.14",u.file_digest(new))
    assert not run_transaction(work,lambda *_:False)
    assert exe.read_bytes()==b"MZnext"
    assert (work/"previous.exe").read_bytes()==b"MZold"
    assert read_json(work/"result.json")["state"]=="restored"


def test_recover_after_interruption_only_replaces_expected_bytes(tmp_path):
    from ui_install import area_for, prepare, recover, read_json
    exe=tmp_path/u.EXE
    exe.write_bytes(b"MZold")
    work=area_for(exe)
    work.mkdir()
    new=work/"new-download.exe"
    new.write_bytes(b"MZnext")
    prepare(exe,new,"0.3.0-alpha.12","0.3.0-alpha.13",u.file_digest(new))
    (work/"prior.exe").write_bytes(b"MZold")
    exe.write_bytes(b"MZdifferent")
    with pytest.raises(u.UpdateError,match="integrity"):
        recover(work)
    assert exe.read_bytes()==b"MZdifferent"
    exe.write_bytes(b"MZnext")
    recover(work)
    assert exe.read_bytes()==b"MZold"
    assert read_json(work/"result.json")["state"]=="restored"


def test_low_space_leaves_no_download_or_replacement(tmp_path, monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(u.shutil,"disk_usage",lambda _:SimpleNamespace(free=0))
    with pytest.raises(u.UpdateError,match="space"):
        u.download(u.select_release([release()],"0.3.0-alpha.12"),tmp_path,
                   opener=lambda _:pytest.fail("no network on known low space"))
    assert not list(tmp_path.iterdir())


def test_scoped_cleanup_preserves_backups_and_live_transactions(tmp_path):
    from ui_install import prune
    stale=tmp_path/("helper-"+"a"*32+".exe")
    unrelated=tmp_path/"user-document.exe"
    backup=tmp_path/"previous.exe"
    journal=tmp_path/"pending.json"
    for p in (stale,unrelated,backup,journal):
        p.write_bytes(b"fixture")
    prune(tmp_path)
    assert stale.exists()
    journal.unlink()
    prune(tmp_path)
    assert not stale.exists() and unrelated.exists() and backup.exists()


def test_http_truncation_does_not_leave_partial_asset(tmp_path):
    from http.client import IncompleteRead
    class Cut(BytesIO):
        def read(self,*args):
            raise IncompleteRead(b"MZ",4)
    r=u.select_release([release()],"0.3.0-alpha.12")
    with pytest.raises(u.UpdateError,match="download"):
        u.download(r,tmp_path,opener=lambda _:Cut())
    assert not list(tmp_path.iterdir())


def test_patch_alpha_order_is_numeric_without_cross_channel():
    assert u.key("0.3.0-alpha.14") < u.key("0.3.0-alpha.14.1") < u.key("0.3.0-alpha.15")
    assert u.key("0.3.0-alpha.14.2") < u.key("0.3.0-alpha.14.10")
    assert u.key("0.3.0-alpha.14.0") is None
    assert u.key("0.3.0-alpha.14.01") is None
    assert u.key("0.3.0-beta.14.1") is None
    assert u.select_release([release("0.3.0-alpha.14.1")],"0.3.0-alpha.14").version=="0.3.0-alpha.14.1"


def test_isolated_test_channel_and_numeric_order(tmp_path):
    from update_controller import Controller
    from ui_install import area_for, prepare, run_transaction, read_json
    def trial(version):
        row = release(version, name="MBRTrackerTest.exe")
        row["tag_name"]="mbr-ui-test-v"+version
        row["assets"][0]["browser_download_url"]=u.asset_url(version,"test")
        return row
    v1="0.3.0-beta.1-test.1"
    v2="0.3.0-beta.1-test.2"
    v10="0.3.0-beta.1-test.10"
    rows=[trial(v2),release("9.0.0-alpha.100"),trial(v10),release(v10)]
    assert u.key(v2) is None
    assert u.channel_for(v1)=="test"
    assert u.channel_for("0.3.0-beta.1-ux.integrated-labs.1") is None
    assert u.select_release(rows,v1,"test").version==v10
    assert u.select_release(rows,"0.3.0-alpha.1").version=="9.0.0-alpha.100"
    assert u.select_release(rows[1:2],v1,"test") is None
    import json
    def opener(url):
        assert url==u.TEST_FEED
        return BytesIO(json.dumps(rows).encode())
    candidate=u.check(v1,channel="test",opener=opener)
    exe=tmp_path/"MBRTrackerTest.exe"
    exe.write_bytes(b"MZprevious")
    controller=Controller(v1,exe)
    assert controller.snapshot()["channel"]=="Test"
    assert controller.snapshot()["enabled"]
    assert Controller("0.3.0-beta.1-ux.integrated-labs.1",exe).snapshot()["channel"]=="Manual"
    work=area_for(exe)
    payload=u.download(candidate,work,channel="test",opener=lambda _:BytesIO(b"MZtest"))
    with pytest.raises(u.UpdateError,match="metadata"):
        prepare(exe,payload,"0.3.0-alpha.1",v10,candidate.digest)
    prepare(exe,payload,v1,v10,candidate.digest)
    assert run_transaction(work,lambda p,v,t:p.read_bytes()==b"MZtest" and v==v10)
    assert read_json(work/"previous.json")["version"]==v1
    assert Controller(v10,exe).snapshot()["rollback"]==v1
    assert Controller("0.3.0-alpha.1",exe).snapshot()["rollback"] is None
