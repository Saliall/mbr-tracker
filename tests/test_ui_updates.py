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
