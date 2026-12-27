"""One automatic startup check must not interrupt a manual check/download."""
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from update_controller import Controller
import ui_updates


class TestStartupCheck(unittest.TestCase):
    def test_auto_check_cannot_restart_a_manual_check_or_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'MBRTrackerTest.exe'
            exe.write_bytes(b'MZ')
            controller=Controller('0.3.0-beta.1-test.2',exe)
            entered,finish=threading.Event(),threading.Event()
            release=ui_updates.Release('0.3.0-beta.1-test.3','',2,'0'*64,'unused')
            def check(*args,**kwargs):
                entered.set()
                if not finish.wait(3): raise RuntimeError('test blocked')
                return release
            with patch('ui_updates.check_test_channel',side_effect=check) as api:
                controller.check()
                self.assertTrue(entered.wait(2))
                self.assertFalse(controller.check_if_idle())
                finish.set()
                for _ in range(100):
                    if controller.snapshot()['state']=='available': break
                    threading.Event().wait(.01)
                self.assertEqual(controller.snapshot()['state'],'available')
                self.assertFalse(controller.check_if_idle())
                self.assertEqual(api.call_count,1)
                self.assertEqual(controller.snapshot()['available'],release.version)

    def test_automatic_check_runs_once_on_idle_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'MBRTrackerTest.exe'
            exe.write_bytes(b'MZ')
            controller=Controller('0.3.0-beta.1-test.2',exe)
            with patch('ui_updates.check_test_channel',return_value=None) as api:
                self.assertTrue(controller.check_if_idle())
                for _ in range(100):
                    if controller.snapshot()['state']=='current': break
                    threading.Event().wait(.01)
                self.assertEqual(controller.snapshot()['state'],'current')
                self.assertFalse(controller.check_if_idle())
                self.assertEqual(api.call_count,1)
