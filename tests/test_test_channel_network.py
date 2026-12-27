"""Public Test manifest, no API quota needed; diagnostics preserve real failures."""
import unittest
from io import BytesIO
from urllib.error import HTTPError, URLError
import json
import socket
import ssl
import ui_updates as u

CURRENT='0.3.0-beta.1-test.3'
NEXT='0.3.0-beta.1-test.4'
MANIFEST={'schema':1,'channel':'test','version':NEXT,'size':321,'sha256':'a'*64}


class Network(unittest.TestCase):
    def test_manifest_bypasses_rate_limited_api(self):
        calls=[]
        def opener(url):
            calls.append(url)
            if url==u.TEST_MANIFEST:return BytesIO(json.dumps(MANIFEST).encode())
            raise HTTPError(url,403,'Forbidden',{'X-RateLimit-Remaining':'0'},None)
        r=u.check_test_channel(CURRENT,opener=opener)
        self.assertEqual(r.version,NEXT)
        self.assertEqual(r.url,u.asset_url(NEXT,'test'))
        self.assertEqual(calls,[u.TEST_MANIFEST])

    def test_manifest_rejects_bad_digest_and_falls_back_to_real_api_error(self):
        for payload in ({**MANIFEST,'sha256':'bad'},{**MANIFEST,'channel':'alpha'},{**MANIFEST,'version':'0.3.0-alpha.9'}):
            def opener(url):
                if url==u.TEST_MANIFEST:return BytesIO(json.dumps(payload).encode())
                raise HTTPError(url,403,'Forbidden',{'X-RateLimit-Remaining':'0','X-RateLimit-Reset':'1798379541'},None)
            with self.assertRaises(u.UpdateError) as ctx:
                u.check_test_channel(CURRENT,opener=opener)
            self.assertEqual(str(ctx.exception),'network')
            self.assertEqual(ctx.exception.detail['kind'],'rate_limit')
            self.assertEqual(ctx.exception.detail['http_status'],403)
            self.assertEqual(ctx.exception.detail['manifest_failure']['kind'],'invalid_manifest')

    def test_dns_tls_and_timeout_not_current(self):
        cases=[(socket.gaierror(-2,'name'), 'dns'),(ssl.SSLCertVerificationError('bad certificate'),'tls_certificate'),(TimeoutError(),'timeout')]
        for failure,kind in cases:
            def opener(url):raise URLError(failure)
            with self.assertRaises(u.UpdateError) as ctx:
                u.check_test_channel(CURRENT,opener=opener)
            self.assertEqual(ctx.exception.detail['kind'],kind)

    def test_equal_verified_manifest_is_current_and_never_uses_api(self):
        manifest={**MANIFEST,'version':CURRENT}
        def opener(url):
            self.assertEqual(url,u.TEST_MANIFEST)
            return BytesIO(json.dumps(manifest).encode())
        self.assertIsNone(u.check_test_channel(CURRENT,opener=opener))

    def test_controller_exposes_and_saves_local_failure_without_current_status(self):
        import tempfile
        import threading
        from pathlib import Path
        from unittest.mock import patch
        from update_controller import Controller
        detail={"phase":"github_api","kind":"rate_limit","http_status":403,"remaining":0}
        with tempfile.TemporaryDirectory() as name:
            folder=Path(name)
            executable=folder/"MBRTrackerTest.exe"
            executable.write_bytes(b"MZ")
            diagnostic=folder/"update-network-diagnostic.json"
            controller=Controller(CURRENT,executable,diagnostic)
            with patch("ui_updates.check_test_channel",side_effect=u.UpdateError("network",detail)):
                controller.check()
                for _ in range(100):
                    if diagnostic.exists():break
                    threading.Event().wait(.01)
            result=controller.snapshot()
            self.assertEqual(result["state"],"error")
            self.assertEqual(result["diagnostic"],detail)
            self.assertEqual(json.loads(diagnostic.read_bytes())["http_status"],403)
