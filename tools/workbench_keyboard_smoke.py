"""Native Qt regression for the desktop shell using an isolated synthetic archive.

From the repo after building the UI:
    python tools/workbench_keyboard_smoke.py --output /tmp/mbr-keyboard
The target contains two fixture-only screenshots and a JSON result.
"""

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import traceback

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", type=Path, required=True)
out = parser.parse_args().output.resolve()
out.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class Shell:
    language = "en"

    def serialize(self, *_):
        pass

    def response(self, *_):
        pass

    def start(self, a, w, p, *others):
        from PySide6.QtCore import QEventLoop, QTimer, Qt, QPoint
        from PySide6.QtTest import QTest

        def js(code):
            ev = QEventLoop()
            r = []
            timer = QTimer()
            timer.setSingleShot(True)
            timer.timeout.connect(ev.quit)
            timer.start(5000)
            p.runJavaScript(
                "JSON.stringify((" + code + "))", lambda x: (r.append(x), ev.quit())
            )
            if not r:
                ev.exec()
            timer.stop()
            if not r:
                raise AssertionError(code)
            return json.loads(r[0]) if r[0] else None

        def wait(expr, secs=8):
            end = time.monotonic() + secs
            while time.monotonic() < end:
                x = js(expr)
                if x:
                    return x
                QTest.qWait(45)
            raise AssertionError(
                "timeout "
                + expr
                + " / "
                + str(js("document.activeElement?.outerHTML.slice(0,200)"))
            )

        def key(k, mod=Qt.KeyboardModifier.NoModifier):
            QTest.keyClick(w.focusProxy() or w, k, mod)
            QTest.qWait(55)

        def click(sel):
            pos = wait(
                "(()=>{const n=document.querySelector("
                + json.dumps(sel)
                + ");if(!n||n.disabled)return null;n.scrollIntoView({block:'nearest'});const r=n.getBoundingClientRect();const x=r.x+r.width/2,y=r.y+r.height/2;return n.contains(document.elementFromPoint(x,y))?[Math.floor(x),Math.floor(y)]:null})()"
            )
            QTest.mouseClick(
                w.focusProxy() or w,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
                QPoint(*pos),
            )
            QTest.qWait(60)

        def work():
            checks = []
            try:
                w.resize(1366, 768)
                w.show()
                w.setFocus()
                wait("!!document.querySelector('[data-page=Overview]')")
                wait("!!document.querySelector('.wb-nav-link')")
                assert (
                    js("document.querySelectorAll('nav button[data-workspace]').length")
                    == 12
                )
                checks.append("twelve destinations")
                mode = "document.querySelector('.wb-layout').dataset.navMode"
                width = int(js("window.innerWidth"))
                wait(f"{mode} === " + json.dumps("full" if width >= 1040 else "rail"))
                w.resize(980, 740)
                wait(f"window.innerWidth < 1040 && {mode} === 'rail'")
                w.resize(1366, 768)
                QTest.qWait(180)
                restored_width = int(js("window.innerWidth"))
                if restored_width >= 1040:
                    wait(f"{mode} === 'full'")
                    checks.append("automatic rail on a narrow window; full labels restored on resize")
                else:
                    # Windows hosted desktop can clamp a top-level window to
                    # 1028px. Verify the actual narrow breakpoint and the manual
                    # override; do not claim a wide viewport was exercised.
                    wait(f"{mode} === 'rail'")
                    checks.append(f"automatic rail verified; display limited to {restored_width}px (wide automatic breakpoint not available)")
                    click(".wb-nav-toggle")
                    wait(f"{mode} === 'full'")
                    assert js("localStorage.getItem('mbr-nav-collapsed')") == "0"
                click(".wb-nav-toggle")
                wait(f"{mode} === 'rail'")
                assert js("localStorage.getItem('mbr-nav-collapsed')") == "1"
                w.resize(1920, 1080)
                QTest.qWait(180)
                assert js(mode) == "rail", "a deliberate override must survive resizing"
                click(".wb-nav-toggle")
                w.resize(1366, 768)
                wait(f"{mode} === 'full'")
                checks.append("persisted full/rail control")
                js("document.querySelector('[data-workspace=Overview]').focus()")
                key(Qt.Key.Key_Down)
                assert js("document.activeElement.dataset.workspace") == "Graphs"
                key(Qt.Key.Key_Return)
                wait("!!document.querySelector('[data-page=Graphs]')")
                checks.append("keyboard navigation")
                click("[data-workspace=Tournaments]")
                wait("!!document.querySelector('[data-page=Tournaments]')")
                assert not js("!!document.querySelector('.workspace-stages')")
                assert not js("!!document.querySelector('.filter-position')")
                click("[data-workspace=Settings]")
                wait("!!document.querySelector('[data-page=Settings]')")
                assert not js(
                    "!!document.querySelector('.workspace-filters')?.getClientRects().length"
                )
                checks.append("archive and local scopes")
                click(".wb-actions .primary")
                wait("!!document.querySelector('.wb-import-result')")
                wait("document.activeElement.matches('.wb-notice .panelhead button')")
                key(Qt.Key.Key_Tab)
                assert js("document.activeElement.matches('.wb-import-result summary')")
                key(Qt.Key.Key_Return)
                wait("document.querySelector('.wb-import-result details').open")
                key(Qt.Key.Key_Tab)
                assert js("document.activeElement.matches('.wb-import-result pre')")
                key(Qt.Key.Key_Tab)
                assert js(
                    "document.activeElement.matches('.wb-notice .panelhead button')"
                )
                key(Qt.Key.Key_Tab, Qt.KeyboardModifier.ShiftModifier)
                assert js("document.activeElement.matches('.wb-import-result pre')")
                raw = js("document.querySelector('.wb-import-result pre').textContent")
                assert "Imported: 1" in raw and "rush: 1" in raw, raw
                assert w.grab().save(str(out / "import-receipt.png"))
                key(Qt.Key.Key_Escape)
                wait("!document.querySelector('.wb-notice')")
                assert js("document.activeElement.matches('.wb-actions .primary')")
                checks.append(
                    "real import, exact report, Tab and Shift-Tab cycle, Escape returns to trigger"
                )
                assert w.grab().save(str(out / "settings.png"))
                result = {"ok": True, "checks": checks}
            except Exception:
                result = {
                    "ok": False,
                    "checks": checks,
                    "exception": traceback.format_exc(),
                }
                w.grab().save(str(out / "failure.png"))
            (out / "result.json").write_text(
                json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            print(result, flush=True)
            a.exit(0 if result["ok"] else 2)

        QTimer.singleShot(500, work)


def main():
    with tempfile.TemporaryDirectory(
        prefix="mbr-shell-test-", ignore_cleanup_errors=True
    ) as folder:
        os.environ["LOCALAPPDATA"] = folder
        import desktop
        from tests.fixtures import walk

        gate = Shell()
        fixture = Path(folder) / "one-synthetic-qt.txt"
        fixture.write_text(walk(100), encoding="utf-8")
        gate.fixture = str(fixture)
        return desktop.main(soak=gate)


if __name__ == "__main__":
    sys.exit(main())
