"""PWA: la página publicada funciona sin conexión y conserva las tiradas propias (Chromium; se omite si no hay navegador)."""

import functools
import json
import http.server
import tempfile
import threading
import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import build_site_demo   # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:             # pragma: no cover
    sync_playwright = None


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipIf(sync_playwright is None, "Playwright no está instalado")
class PwaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = build_site_demo.build(Path(tempfile.mkdtemp()) / "site")
        handler = functools.partial(Quiet, directory=str(cls.site))
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://localhost:{cls.server.server_address[1]}/index.html"
        try:
            cls.pw = sync_playwright().start()
            cls.browser = cls.pw.chromium.launch()
        except Exception as exc:
            cls.server.shutdown()
            raise unittest.SkipTest(f"sin Chromium: {exc}")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.server.shutdown()

    def test_sin_conexion_y_tiradas_que_no_caducan(self):
        context = self.browser.new_context()
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(self.url)
        page.evaluate("navigator.serviceWorker.ready.then(() => true)")
        page.reload()                                                           # la recarga ya la sirve el service worker
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        cached = page.evaluate("caches.keys().then(async (k) => (await (await caches.open(k[0])).keys()).length)")
        self.assertGreaterEqual(cached, 10)

        context.set_offline(True)
        page.reload()
        page.fill("#login-user", "arquera")
        page.fill("#login-pass", "1234")
        page.click("#login-form button[type=submit]")
        page.wait_for_selector("#app:not([hidden])")
        self.assertIn("Sin conexión", page.inner_text("#net-state"))

        page.evaluate("state.reg.ends = []; state.reg.current = [{label: '10'}, {label: '9'}, {label: '8'}]; saveRegister(); render();")      # anotar sin red
        stored = page.evaluate("JSON.parse(localStorage.getItem('apa-mis-tiradas-v1') || '[]')")
        self.assertEqual(len(stored), 1)
        self.assertTrue(stored[0]["own"])

        page.evaluate("localStorage.removeItem('apa-demo-v3')")                 # como si la demostración hubiera caducado
        page.reload()
        page.fill("#login-user", "arquera")
        page.fill("#login-pass", "1234")
        page.click("#login-form button[type=submit]")
        page.wait_for_selector("#app:not([hidden])")
        self.assertTrue(page.evaluate("state.sessions.some((s) => s.own)"))     # la tirada sigue ahí

        data = page.evaluate("(() => { let out; const o = URL.createObjectURL; URL.createObjectURL = (b) => { out = b; return o.call(URL, b); }; exportOwn(); URL.createObjectURL = o; return out.text(); })()")
        exported = json.loads(data)
        self.assertEqual((exported["app"], exported["version"], len(exported["sessions"])), ("archery-performance-analytics", 1, 1))
        self.assertEqual(exported["sessions"][0]["ends"][0]["arrows"], ["10", "9", "8"])
        self.assertEqual(errors, [])
        context.close()


if __name__ == "__main__":
    unittest.main()
