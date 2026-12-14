"""Streamlit de mentira para probar que las pantallas se ejecutan sin errores (no dibuja nada).

Los botones devuelven False, los desplegables eligen la opción indicada por `index` (o la primera) y los campos de texto
devuelven su valor por defecto. Sirve para detectar nombres mal escritos o llamadas imposibles, no para ver cómo queda.
"""

class Ctx:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def __getattr__(self, name):
        return lambda *a, **k: Ctx()

    def button(self, *a, **k):
        return False

    def metric(self, *a, **k):
        return None

    def __iter__(self):
        return iter([])


class State(dict):
    __getattr__ = dict.get


class FakeStreamlit:
    def __init__(self, session=None):
        self.session_state = State(session or {})
        self.calls = []
        self.column_config = Ctx()

    def cache_resource(self, fn=None, **kw):
        return fn if fn else (lambda f: f)

    def __getattr__(self, name):
        def call(*a, **k):
            self.calls.append((name, a, k))
            return Ctx()
        return call

    def tabs(self, labels):
        return [Ctx() for _ in labels]

    def columns(self, spec):
        return [Ctx() for _ in range(spec if isinstance(spec, int) else len(spec))]

    def form(self, *a, **k):
        return Ctx()

    def sidebar_ctx(self):
        return Ctx()

    @property
    def sidebar(self):
        return Ctx()

    def button(self, *a, **k):
        return False

    form_submit_button = button

    def selectbox(self, label, options, index=0, **k):
        options = list(options)
        return options[index] if options else None

    def radio(self, label, options, **k):
        return list(options)[0]

    def pills(self, *a, **k):
        return k.get("default")                  # nadie pulsa ninguna tecla

    def time_input(self, label, **k):
        return k.get("value")

    def number_input(self, label, **k):
        return k.get("value")

    def multiselect(self, *a, **k):
        return []

    def text_input(self, label, value="", **k):
        return value

    text_area = text_input

    def file_uploader(self, *a, **k):
        return None

    def data_editor(self, df, **k):
        return df

    def rerun(self):
        raise RuntimeError("rerun")

    def download_button(self, *a, **k):
        self.calls.append(("download_button", a, k))
        return False
