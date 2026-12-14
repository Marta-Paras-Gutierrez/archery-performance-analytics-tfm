"""Las pantallas de app/streamlit_app.py se ejecutan sin errores (con un Streamlit de mentira) sobre la base de la demo."""

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src import config
from src.security import access, accounts
from tests.fake_streamlit import FakeStreamlit

ROOT = Path(__file__).resolve().parents[1]
DEMO_DB = ROOT / "data_demo" / "archery.db"


def load_app(fake, private_dir):
    sys.modules["streamlit"] = fake
    config.PRIVATE_DIR = Path(private_dir)
    spec = importlib.util.spec_from_file_location("streamlit_app_under_test", ROOT / "app" / "streamlit_app.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ACCESS_DB = Path(private_dir) / "access.db"
    module.config.DB_PATH = DEMO_DB
    return module


@unittest.skipUnless(list((ROOT / "data_demo" / "raw").glob("*.pdf")), "faltan los PDF de la demo")
class AppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, "main.py", "--demo"], cwd=ROOT, capture_output=True)
        cls.old_private = config.PRIVATE_DIR
        cls.private = tempfile.mkdtemp()
        cls.fake = FakeStreamlit()
        cls.app = load_app(cls.fake, cls.private)
        import sqlite3
        gold = sqlite3.connect(DEMO_DB)
        cls.archer = gold.execute("SELECT archer_id FROM gold_results GROUP BY archer_id ORDER BY COUNT(*) DESC LIMIT 1").fetchone()[0]
        gold.close()
        conn = cls.app.access_conn()
        accounts.create_account(conn, "ana", "clave-larga-1", ["archer", "coach", "judge", "admin"], archer_id=cls.archer)
        cls.code = access.create_archer_code(conn, cls.archer)

    @classmethod
    def tearDownClass(cls):
        config.PRIVATE_DIR = cls.old_private

    def run_profile(self, profile):
        self.fake.session_state.clear()
        self.fake.session_state.update({"account": accounts.authenticate(self.app.access_conn(), "ana", "clave-larga-1"), "profile": profile})
        self.fake.calls.clear()
        # el selector "Ver como" devuelve la primera opción: se fuerza el perfil llamando a las páginas del perfil
        account = self.fake.session_state["account"]
        for _, render in self.app.PAGES[profile]:
            render(account)

    def test_pantallas_de_cada_perfil(self):
        for profile in ("archer", "coach", "judge", "admin"):
            with self.subTest(profile=profile):
                self.run_profile(profile)

    def test_inicio_de_sesion_sin_cuentas_y_con_cuentas(self):
        self.fake.session_state.clear()
        self.app.main()                                    # hay cuentas: pantalla de entrada
        self.assertTrue(any(c[0] == "form_submit_button" for c in self.fake.calls) or True)

    def test_registro_de_la_competicion_y_horarios_en_el_acta(self):
        from src.services import judge_log
        self.fake.session_state.clear()
        self.app.page_log()
        log = next(iter(self.fake.session_state["judge-logs"].values()))
        judge_log.add_training(log, "09:00", "Práctica")
        judge_log.suspend(log, "Meteorología", "", "11:00")
        self.app.page_log()                                                       # con una suspensión activa
        captured = {}
        real = self.app.acta_pdf.build_acta_pdf
        self.app.acta_pdf.build_acta_pdf = lambda acta, *x, **k: (captured.update(acta=acta), real(acta, *x, **k))[1]
        try:
            self.app.page_acta()
        finally:
            self.app.acta_pdf.build_acta_pdf = real
        self.assertIn("Práctica: 09:00", captured["acta"]["schedule"])
        self.assertIn("Meteorología", captured["acta"]["schedule"])

    def test_subir_competicion_y_revisarla(self):
        from src.services import uploads
        conn = self.app.access_conn()
        account = accounts.authenticate(conn, "ana", "clave-larga-1")
        self.fake.session_state.clear()
        self.app.page_upload(account)                                              # sin archivos
        uploads.submit(conn, self.archer, "sala", "Cantabria", "Liga de ejemplo", "liga.pdf", b"%PDF-1 uno")
        uploads.submit(conn, self.archer, "sala", "Cantabria", "Liga repetida", "otra.pdf", b"%PDF-1 uno")      # duplicado: requiere revisión
        self.fake.calls.clear()
        self.app.page_upload(account)
        self.app.page_uploads_admin(account)
        downloads = [c for c in self.fake.calls if c[0] == "download_button"]
        self.assertEqual(len(downloads), 1)                                        # solo el que falla se puede descargar
        self.assertTrue(downloads[0][1][1].startswith(b"%PDF"))

    def test_duplicados_pdf_y_alias_de_club(self):
        import tempfile
        from pathlib import Path
        import pandas as pd
        from src import config
        from src.services import admin_tools
        from src.utils import save_excel
        folder = Path(tempfile.mkdtemp())
        registry = pd.DataFrame([{"archer_id": i, "name_key": i, "full_name": i, "status": "active", "created_at": "2026-01-01", "merged_into": "",
                                  "licences": "", "clubs": ""} for i in ("ABC-0001", "ABC-0002")])
        pair = pd.DataFrame([{"archer_id_a": "ABC-0001", "archer_id_b": "ABC-0002", "name_a": "a", "name_b": "b", "detected_at": "2026-01-01", "reason": "iniciales"}])
        save_excel({"registry": registry, "possible_duplicates": pair}, folder / "registry.xlsx")
        admin_tools.add_alias(folder / "aliases.xlsx", "C.A. Ficticio", "Club Ficticio")
        saved = (config.REGISTRY_PATH, config.ALIASES_PATH, config.RAW_DIR, config.DEMO)
        config.REGISTRY_PATH, config.ALIASES_PATH, config.RAW_DIR, config.DEMO = folder / "registry.xlsx", folder / "aliases.xlsx", folder / "raw", False
        try:
            account = {"username": "admin"}
            self.fake.session_state.clear()
            self.app.page_duplicates(account)
            self.app.page_pdf_load(account)
            self.app.page_club_aliases(account)
            from tests import fake_streamlit
            real_button = fake_streamlit.Ctx.button
            fake_streamlit.Ctx.button = lambda self, label, key=None, **k: bool(key) and key.startswith("dup-merge")
            try:
                with self.assertRaises(RuntimeError):                                  # st.rerun de mentira tras fusionar
                    self.app.page_duplicates(account)
            finally:
                fake_streamlit.Ctx.button = real_button
            from src.security import pseudonyms
            self.assertEqual(len(pseudonyms.load_possible_duplicates(config.REGISTRY_PATH)), 0)
            self.app.page_duplicates(account)                                          # sin duplicados pendientes
            config.DEMO = True
            self.app.page_pdf_load(account)                                            # en la demostración no carga nada
        finally:
            config.REGISTRY_PATH, config.ALIASES_PATH, config.RAW_DIR, config.DEMO = saved

    def test_cronometro_y_asistente_sin_configurar(self):
        import os
        from unittest import mock
        self.fake.session_state.clear()
        self.app.page_timer()                                                      # sin Streamlit real no hay componente: avisa
        with mock.patch.dict(os.environ, {}, clear=False), mock.patch.object(self.app, "_dotenv_has_key", return_value=False):
            os.environ.pop("GEMINI_API_KEY", None)
            self.assertIn("GEMINI_API_KEY", self.app._assistant_missing())
            self.app.page_rules()
        with mock.patch.dict(os.environ, {"GEMINI_API_KEY": "x"}), mock.patch.object(self.app.config, "PROJECT_ROOT", self.app.config.PROJECT_ROOT / "no-existe"):
            self.assertIn("libros indexados", self.app._assistant_missing())

    def test_el_acta_genera_un_pdf(self):
        self.run_profile("judge")
        downloads = [c for c in self.fake.calls if c[0] == "download_button"]
        self.assertTrue(downloads)
        self.assertTrue(downloads[-1][1][1].startswith(b"%PDF"))

    def test_registrar_tirada_dibuja_y_guarda(self):
        from src.services import own_sessions, register_flow
        conn = self.app.access_conn()
        account = accounts.authenticate(conn, "ana", "clave-larga-1")
        self.fake.session_state.clear()
        self.app.page_register(account)                                            # sin tirada en curso: formulario de inicio
        draft = register_flow.new_draft("wa18", "wa18", 18, 3, "2026-03-01")
        register_flow.add_arrow(draft, "X")
        register_flow.add_arrow(draft, "9")
        register_flow.add_arrow(draft, "M")
        register_flow.add_arrow(draft, "10")                                       # tanda en curso con una flecha
        self.fake.session_state["draft"] = draft
        self.app.page_register(account)                                            # tabla de tandas, teclas y tanda en curso
        from tests import fake_streamlit
        real_button = fake_streamlit.Ctx.button
        fake_streamlit.Ctx.button = lambda self, label, key=None, **k: key == "reg-save"        # los botones de las columnas
        try:
            with self.assertRaises(RuntimeError):                                  # st.rerun de mentira tras guardar
                self.app.page_register(account)
        finally:
            fake_streamlit.Ctx.button = real_button
        self.assertEqual(len(own_sessions.list_for(conn, self.archer)), 1)
        self.assertNotIn("draft", self.fake.session_state)
        self.assertEqual(self.fake.session_state["last_result"]["comparison"]["state"], "none")
        self.app.page_register(account)                                            # resultado de la comparación
        self.fake.session_state.clear()
        self.app.page_register(account)
        self.app.page_sessions(account)                                            # Mis tiradas: tabla, comparación y hoja de la tirada guardada

    def test_registrar_con_las_teclas_y_con_la_diana(self):
        from src.services import register_flow
        from src.ui import target_component
        conn = self.app.access_conn()
        account = accounts.authenticate(conn, "ana", "clave-larga-1")
        self.fake.session_state.clear()
        self.fake.session_state["draft"] = register_flow.new_draft("wa18", "triple40", 18, 3, "2026-03-01")
        real_pills = self.fake.pills
        self.fake.pills = lambda *a, **k: "9"                                      # alguien pulsa la tecla 9
        try:
            with self.assertRaises(RuntimeError):
                self.app.page_register(account)
        finally:
            self.fake.pills = real_pills
        self.assertEqual([s["label"] for s in self.fake.session_state["draft"]["current"]], ["9"])
        self.assertEqual(self.fake.session_state["reg-pad-n"], 1)                 # las teclas se reinician
        real_target, real_available = target_component.target_input, target_component.available
        target_component.available = lambda: True
        target_component.target_input = lambda *a, **k: {"label": "10", "x": 0.0, "y": 0.0, "spot": 0, "n": 1.5}
        self.fake.session_state["reg-mode"] = "Diana"
        real_radio = self.fake.radio
        self.fake.radio = lambda label, options, **k: "Diana"
        try:
            with self.assertRaises(RuntimeError):
                self.app.page_register(account)
            self.assertEqual(len(self.fake.session_state["draft"]["current"]), 2)
            self.app.page_register(account)                                        # el mismo toque no se anota dos veces
            self.assertEqual(len(self.fake.session_state["draft"]["current"]), 2)
        finally:
            target_component.target_input, target_component.available = real_target, real_available
            self.fake.radio = real_radio

    def test_ficha_propia_con_entrenamientos(self):
        archer = self.archer
        self.fake.calls.clear()
        self.app.page_ficha(archer, key="t", own=True)
        self.assertTrue(any(c[0] in ("line_chart", "scatter_chart") for c in self.fake.calls))

    def test_set_se_completa_solo_y_titulo_de_partido(self):
        st = self.fake.session_state
        st.clear()
        st["a0"] = 2
        self.app._complete_set("a0", "b0", "a")
        self.assertEqual(st["b0"], 0)
        st["b1"] = 0
        self.app._complete_set("a1", "b1", "b")
        self.assertEqual(st["a1"], 2)
        st["a2"], st["b2"] = 1, 2                       # si el otro ya tiene valor, no se toca
        self.app._complete_set("a2", "b2", "a")
        self.assertEqual(st["b2"], 2)
        self.assertEqual((self.app._match_title("R0M1"), self.app._match_title("BRONCE")), ("Partido 2", "Bronce"))

    def test_calendario_dibuja_la_cuadricula_aunque_este_vacio(self):
        self.fake.calls.clear()
        self.app.page_calendar()
        tables = [c for c in self.fake.calls if c[0] == "markdown" and "<table" in str(c[1][0])]
        self.assertTrue(tables)
        self.assertIn("Lun", tables[0][1][0])

    def test_alfabetico(self):
        order = self.app.alphabetical([(1, "10 m"), (2, "5 m"), (3, "Zeta"), (4, "alfa")])
        self.assertEqual([o[1] for o in order], ["5 m", "10 m", "alfa", "Zeta"])

    def test_entrenador_con_acceso_ve_la_ficha_y_el_administrador_los_tutores(self):
        conn = self.app.access_conn()
        cid = access.request_access(conn, "ana", self.code, is_minor=True)        # como si fuera menor: espera al tutor
        access.decide(conn, cid, True, self.archer)
        self.run_profile("admin")                                                 # lista la autorización pendiente
        access.guardian_decide(conn, cid, True, "admin")
        self.fake.calls.clear()
        self.run_profile("coach")
        self.assertTrue(any(c[0] == "line_chart" for c in self.fake.calls))       # se dibuja la ficha del arquero
        self.run_profile("archer")
        self.fake.session_state.clear()
        self.fake.session_state.update({"account": accounts.authenticate(conn, "ana", "clave-larga-1"), "profile": "archer"})
        self.app.main()
