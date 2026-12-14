"""Cronómetro en HTML: fases, pausa, repetir, tandas completadas y cronómetro libre (con Chromium; se omite si no hay navegador)."""

import unittest

from src.ui import timer_component

try:
    from playwright.sync_api import sync_playwright
except ImportError:             # pragma: no cover
    sync_playwright = None


def skew(page, ms):
    page.evaluate(f"window.__skew = (window.__skew || 0) + {ms}")
    page.wait_for_timeout(250)          # un par de ciclos del reloj interno (100 ms)


@unittest.skipIf(sync_playwright is None, "Playwright no está instalado")
class TimerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.pw = sync_playwright().start()
            cls.browser = cls.pw.chromium.launch()
        except Exception as exc:        # sin navegador instalado
            raise unittest.SkipTest(f"sin Chromium: {exc}")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def setUp(self):
        self.page = self.browser.new_page()
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.set_content(timer_component.html())
        self.page.evaluate("document.getElementById('sound').click()")        # sin pitidos en las pruebas

    def tearDown(self):
        self.assertEqual(self.errors, [])
        self.page.close()

    def text(self, ident):
        return self.page.inner_text(f"#{ident}").strip()

    def test_estado_inicial(self):
        self.assertEqual((self.text("phase"), self.text("time")), ("LISTO", "00:10"))
        self.assertTrue(self.page.is_disabled("#repeat"))
        self.assertTrue(self.page.is_disabled("#skip"))

    def test_preparacion_tiro_y_fin(self):
        self.page.click("#start")
        self.assertEqual(self.text("phase"), "PREPARACIÓN")
        self.assertFalse(self.page.is_disabled("#skip"))
        skew(self.page, 10_500)
        self.assertEqual(self.text("phase"), "¡TIRA!")
        self.assertEqual(self.text("sub"), "Tanda 1")
        skew(self.page, 95_000)                                                  # quedan unos 25 s de 120
        self.assertEqual(self.text("phase"), "¡TIRA! · ÚLTIMOS 30 s")
        skew(self.page, 30_000)
        self.assertEqual((self.text("phase"), self.text("done")), ("FIN DE LA TANDA", "1"))
        self.assertEqual(self.text("sub"), "Se han completado 1 tanda")

    def test_pausa_y_reanudacion_conservan_el_tiempo(self):
        self.page.click("#start")
        skew(self.page, 10_500)
        skew(self.page, 20_000)
        self.page.click("#start")                                                # pausa
        self.assertEqual(self.text("start"), "▶ Seguir")
        shown = self.text("time")
        skew(self.page, 60_000)                                                  # parado: no avanza
        self.assertEqual(self.text("time"), shown)
        self.page.click("#start")
        self.assertEqual(self.text("start"), "⏸ Pausar")

    def test_saltar_repetir_y_reiniciar(self):
        self.page.click("#start")
        self.page.click("#skip")
        self.assertEqual(self.text("phase"), "¡TIRA!")
        skew(self.page, 125_000)
        self.assertEqual(self.text("done"), "1")
        self.page.click("#repeat")                                               # repetir una tanda terminada no la cuenta
        self.assertEqual((self.text("phase"), self.text("done")), ("PREPARACIÓN", "0"))
        self.page.click("#reset")
        self.assertEqual(self.text("phase"), "LISTO")
        self.page.click("#zero")

    def test_ajustes(self):
        self.page.click("#prep button[data-v='0']")
        self.assertEqual(self.text("time"), "02:00")                             # sin preparación se ve el tiempo de tiro
        self.page.click("#start")
        self.assertEqual(self.text("phase"), "¡TIRA!")
        self.page.click("#reset")
        self.page.select_option("#arrows", "6")
        self.assertEqual(self.text("time"), "04:00")
        self.assertEqual(self.page.get_attribute("#shoot button[data-v='240']", "aria-pressed"), "true")
        self.assertIn("4 min para 6", self.text("ref"))

    def test_cronometro_libre_con_vueltas(self):
        self.assertTrue(self.page.is_disabled("#flap"))
        self.page.click("#fstart")
        skew(self.page, 4_000)
        self.page.click("#flap")
        skew(self.page, 3_000)
        self.page.click("#flap")
        rows = self.page.locator("#laps tbody tr")
        self.assertEqual(rows.count(), 2)
        first, second = [rows.nth(i).inner_text().split() for i in range(2)]
        self.assertTrue(first[1].startswith("00:04"))                            # primer parcial ≈ 4 s
        self.assertTrue(second[1].startswith("00:03"))                           # segundo parcial ≈ 3 s
        self.assertTrue(second[2].startswith("00:07"))                           # acumulado ≈ 7 s
        self.page.click("#fstart")
        self.assertEqual(self.text("fstart"), "▶ Iniciar")
        self.page.click("#freset")
        self.assertEqual(self.text("free"), "00:00.0")
        self.assertTrue(self.page.is_hidden("#laps"))


if __name__ == "__main__":
    unittest.main()
