"""Diana táctil de Streamlit: el componente usa el mismo target.js que el prototipo y devuelve el toque."""

import hashlib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONT = ROOT / "src" / "ui" / "target_frontend"


class SameTargetJsTest(unittest.TestCase):
    def test_target_js_es_el_del_prototipo(self):
        # si se cambia el del prototipo hay que copiarlo: cp docs/mockup/prototipo/target.js src/ui/target_frontend/
        a = hashlib.sha256((ROOT / "docs" / "mockup" / "prototipo" / "target.js").read_bytes()).hexdigest()
        b = hashlib.sha256((FRONT / "target.js").read_bytes()).hexdigest()
        self.assertEqual(a, b)


class ComponentInBrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from playwright.sync_api import sync_playwright
            cls.pw = sync_playwright().start()
            cls.browser = cls.pw.chromium.launch()
        except Exception as exc:           # sin Playwright o sin navegador (CI): se omite
            raise unittest.SkipTest(f"sin navegador: {exc}")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def open(self, face, disabled=False, arrows=None):
        page = self.browser.new_page(viewport={"width": 400, "height": 1100})
        self.messages = []
        page.expose_function("record", lambda m: self.messages.append(m))
        page.add_init_script("window.addEventListener('message', e => { if (e.data && e.data.isStreamlitMessage) window.record(e.data); });")
        page.goto((FRONT / "index.html").as_uri())
        page.evaluate("(a) => window.postMessage({ type: 'streamlit:render', args: a }, '*')", {"face": face, "arrows": arrows or [], "disabled": disabled})
        page.wait_for_selector("svg#t")
        return page

    def taps(self):
        return [m["value"] for m in self.messages if m["type"] == "streamlit:setComponentValue"]

    def test_avisa_de_que_esta_listo_y_del_alto(self):
        page = self.open("wa18")
        page.wait_for_timeout(100)
        types = [m["type"] for m in self.messages]
        self.assertIn("streamlit:componentReady", types)
        self.assertIn("streamlit:setFrameHeight", types)
        page.close()

    def test_el_centro_es_una_x_y_el_borde_un_punto_bajo(self):
        page = self.open("wa18")
        box = page.locator("svg#t").bounding_box()
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.mouse.click(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.07)
        page.wait_for_timeout(100)
        first, second = self.taps()
        self.assertEqual(first["label"], "X")
        self.assertIn(second["label"], ["1", "2", "3"])
        self.assertNotEqual(first["n"], second["n"])
        page.close()

    def test_el_triple_devuelve_la_diana_tocada(self):
        page = self.open("triple40")
        box = page.locator("svg#t").bounding_box()
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.17)       # diana de arriba
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] * 0.83)       # diana de abajo
        page.wait_for_timeout(100)
        top, bottom = self.taps()
        self.assertEqual((top["spot"], bottom["spot"]), (0, 2))
        page.close()

    def test_nfaa_devuelve_5x_en_el_aro_interior(self):
        page = self.open("nfaa5")
        box = page.locator("svg#t").bounding_box()
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.wait_for_timeout(100)
        self.assertEqual(self.taps()[0]["label"], "5X")
        page.close()

    def test_desactivada_no_devuelve_nada(self):
        page = self.open("wa18", disabled=True)
        box = page.locator("svg#t").bounding_box()
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.wait_for_timeout(100)
        self.assertEqual(self.taps(), [])
        page.close()

    def test_dibuja_las_flechas_ya_anotadas(self):
        page = self.open("wa18", arrows=[{"x": 1, "y": 1, "spot": 0, "cur": True}, {"x": -2, "y": 0, "spot": 0, "cur": False}])
        self.assertEqual(page.locator("svg#t circle[pointer-events=none]").count(), 2)
        page.close()


if __name__ == "__main__":
    unittest.main()
