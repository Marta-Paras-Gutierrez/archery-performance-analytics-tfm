"""Seudonimización de arqueros: el nombre real solo vive en un registro privado.

Las capas Silver y Gold y la base de datos solo contienen `archer_id` (siglas + número
secuencial, p. ej. "CRJ-0007"). La correspondencia nombre <-> archer_id se guarda en
data/private/archer_registry.xlsx, que está fuera del repositorio (.gitignore).

- El número es global y nunca se reutiliza, ni siquiera tras borrar a un arquero.
- La misma persona recibe siempre el mismo archer_id aunque la fuente cambie el orden del
  nombre ("Nombre Apellidos", "Apellidos Nombre", "Apellidos, Nombre"): la clave de
  identidad es el conjunto de palabras ordenadas alfabéticamente.
- La licencia, cuando la fuente la trae, manda sobre el nombre: la misma licencia es la misma
  persona aunque el nombre esté escrito distinto. Una persona puede tener varias licencias
  (nacional y autonómica, provisional y oficial); no se distinguen por su número.
- Mismo nombre con otra licencia: se une solo si coincide el club; si no, se trata como persona
  distinta y se anota para revisar (puede ser un homónimo o un cambio de club).
- Coincidencias dudosas (iniciales: "Julio A." frente a "Julio Andrés") NO se unen solas:
  se anotan en la hoja "possible_duplicates" y se unen a mano con merge_archers().
- Limitación: dos personas con el mismo nombre completo compartirían identificador; en ese
  caso se corrige a mano en el registro. Las hojas de campo no incluyen club ni licencia.
- Es seudonimización, no anonimización: con el registro se puede reidentificar, por eso
  el registro es el único fichero sensible.
"""

import logging
import re
import unicodedata
from datetime import date

import pandas as pd

from src.utils import save_excel

logger = logging.getLogger(__name__)

REGISTRY_COLUMNS = ["archer_id", "name_key", "full_name", "status", "created_at", "merged_into",
                    "licences", "clubs"]       # licencias y clubes vistos, separados por ";"
DUPLICATE_COLUMNS = ["archer_id_a", "archer_id_b", "name_a", "name_b", "detected_at", "reason"]
PARTICLES = {"de", "del", "la", "las", "los", "el", "y", "da", "do", "di", "van", "von"}


def normalize_name(name):
    """Minúsculas, sin tildes y con espacios simples: 'Martín  Ruiz' -> 'martin ruiz'."""
    text = unicodedata.normalize("NFKD", str(name))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^\w\s]", " ", text)          # comas y puntos: "Pérez, Ana" -> "pérez ana"
    return re.sub(r"\s+", " ", text).strip().lower()


def canonical_key(name):
    """Clave de identidad independiente del orden: palabras ordenadas ('ana perez' = 'perez ana')."""
    return " ".join(sorted(normalize_name(name).split()))


def _initial_compatible(key_a, key_b):
    """True si dos nombres solo difieren por iniciales o por palabras que faltan.

    Se exigen al menos dos palabras idénticas para no marcar coincidencias sin sentido.
    """
    short, long_ = sorted((key_a.split(), key_b.split()), key=len)
    free, exact = list(long_), 0
    for token in short:
        if token in free:
            free.remove(token)
            exact += 1
            continue
        partner = next((w for w in free if len(token) == 1 and w.startswith(token)
                        or len(w) == 1 and token.startswith(w)), None)
        if partner is None:
            return False
        free.remove(partner)
    return exact >= 2 and key_a != key_b


def make_initials(name_key):
    """Siglas de las palabras del nombre, sin partículas (de, la, del...)."""
    words = [w for w in re.findall(r"[a-z]+", name_key) if w not in PARTICLES]
    return "".join(w[0] for w in words).upper() or "X"


def load_registry(registry_path):
    """Lee el registro privado; si no existe, devuelve uno vacío.

    Los registros creados antes de existir la columna merged_into siguen siendo válidos.
    """
    if not registry_path.exists():
        return pd.DataFrame(columns=REGISTRY_COLUMNS)
    registry = pd.read_excel(registry_path, sheet_name="registry", dtype=str).fillna("")
    for column in REGISTRY_COLUMNS:
        if column not in registry.columns:
            registry[column] = ""
    return registry[REGISTRY_COLUMNS]


def load_possible_duplicates(registry_path):
    """Pares pendientes de revisión (hoja possible_duplicates del registro)."""
    if not registry_path.exists():
        return pd.DataFrame(columns=DUPLICATE_COLUMNS)
    try:
        duplicates = pd.read_excel(registry_path, sheet_name="possible_duplicates",
                                   dtype=str).fillna("")
    except ValueError:                      # registro antiguo sin esa hoja
        return pd.DataFrame(columns=DUPLICATE_COLUMNS)
    for column in DUPLICATE_COLUMNS:
        if column not in duplicates.columns:
            duplicates[column] = ""
    return duplicates[DUPLICATE_COLUMNS]


def _next_number(registry):
    """Siguiente número libre; cuenta también los arqueros borrados para no repetirlo."""
    numbers = registry["archer_id"].str.extract(r"-(\d+)$")[0].dropna().astype(int)
    return int(numbers.max()) + 1 if len(numbers) else 1


def _save_registry(registry, registry_path, duplicates=None):
    if duplicates is None:
        duplicates = load_possible_duplicates(registry_path)
    save_excel({"registry": registry, "possible_duplicates": duplicates}, registry_path)
    try:
        registry_path.chmod(0o600)          # solo el propietario (en Windows no tiene efecto)
    except OSError:
        pass


def _known_keys(registry):
    """{clave canónica: archer_id}. Un nombre unido (merged) resuelve al arquero que se conserva."""
    known = {}
    for row in registry.itertuples():
        if row.status == "active":
            known[canonical_key(row.name_key)] = row.archer_id
        elif row.status == "merged" and row.name_key:
            known.setdefault(canonical_key(row.name_key), row.merged_into)
    return known


def _split(value):
    """Lista guardada como 'a;b' -> conjunto."""
    return {v for v in str(value).split(";") if v}


def clean_licence(value):
    """Licencia como texto sin decimales ('117826'); None si falta o no es utilizable."""
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    return text if text.isdigit() else None


def assign_archer_ids(names, registry_path, licences=None, clubs=None):
    """Devuelve el archer_id de cada nombre (en el mismo orden), dando de alta a los nuevos.

    Orden de decisión por fila:
    1. Licencia ya conocida -> esa persona (aunque el nombre se escriba distinto).
    2. Nombre conocido -> esa persona; si trae una licencia nueva y el arquero ya tenía otras,
       solo se une si el club coincide; si no, se crea una persona nueva y se anota para revisar.
    3. Nombre nuevo -> persona nueva (con aviso si se parece por iniciales a otra).
    Cada vez que se ve a alguien se actualizan sus licencias y clubes en el registro.
    """
    registry = load_registry(registry_path)
    duplicates = load_possible_duplicates(registry_path)
    known = _known_keys(registry)
    names = list(names)
    licences = [clean_licence(v) for v in (licences if licences is not None else [None] * len(names))]
    clubs = [normalize_name(v) if v is not None and pd.notna(v) else None
             for v in (clubs if clubs is not None else [None] * len(names))]

    index = {row.archer_id: i for i, row in enumerate(registry.itertuples())}
    by_licence = {}
    for row in registry.itertuples():
        target = row.archer_id if row.status == "active" else row.merged_into
        if row.status in ("active", "merged"):
            for number in _split(row.licences):
                by_licence.setdefault(number, target)
    new_rows, pending, new_pairs, ids = [], {}, [], []
    next_number = _next_number(registry)
    today = date.today().isoformat()

    def seen(archer_id, licence, club):
        """Anota licencia y club vistos (en filas existentes o nuevas)."""
        if archer_id in pending:
            row = pending[archer_id]
        else:
            row = None
        for field, value in (("licences", licence), ("clubs", club)):
            if not value:
                continue
            if row is not None:
                row[field] = ";".join(sorted(_split(row[field]) | {value}))
            else:
                position = index[archer_id]
                registry.at[position, field] = ";".join(sorted(_split(registry.at[position, field]) | {value}))

    def create(name, key, licence, club, reason=None, other_id=None):
        nonlocal next_number
        archer_id = f"{make_initials(normalize_name(name))}-{next_number:04d}"
        next_number += 1
        row = {"archer_id": archer_id, "name_key": normalize_name(name),
               "full_name": str(name).strip(), "status": "active", "created_at": today,
               "merged_into": "", "licences": "", "clubs": ""}
        new_rows.append(row)
        pending[archer_id] = row
        known[key] = archer_id
        if reason and other_id:
            new_pairs.append({"archer_id_a": other_id, "archer_id_b": archer_id,
                              "name_a": "", "name_b": normalize_name(name),
                              "detected_at": today, "reason": reason})
        return archer_id

    active_names = {row.archer_id: row.name_key for row in registry.itertuples()
                    if row.status == "active"}
    for name, licence, club in zip(names, licences, clubs):
        key = canonical_key(name)
        if licence and licence in by_licence:
            archer_id = by_licence[licence]
            known.setdefault(key, archer_id)             # variante de nombre: la misma persona
        elif key in known:
            archer_id = known[key]
            record = pending[archer_id] if archer_id in pending else registry.iloc[index[archer_id]]
            owned, owned_clubs = _split(record["licences"]), _split(record["clubs"])
            if licence and owned and licence not in owned and club not in owned_clubs:
                archer_id = create(name, key + "#" + licence, licence, club,
                                   "mismo nombre, otra licencia y otro club", archer_id)
        else:
            archer_id = create(name, key, licence, club)
            for other_id, other_key in active_names.items():
                if _initial_compatible(key, canonical_key(other_key)):
                    new_pairs.append({"archer_id_a": other_id, "archer_id_b": archer_id,
                                      "name_a": other_key, "name_b": normalize_name(name),
                                      "detected_at": today, "reason": "iniciales"})
            active_names[archer_id] = normalize_name(name)
        if licence:
            by_licence.setdefault(licence, archer_id)
        seen(archer_id, licence, club)
        ids.append(archer_id)

    if new_rows or licences or clubs:
        registry = pd.concat([registry, pd.DataFrame(new_rows, columns=REGISTRY_COLUMNS)],
                             ignore_index=True) if new_rows else registry
        duplicates = pd.concat([duplicates, pd.DataFrame(new_pairs, columns=DUPLICATE_COLUMNS)],
                               ignore_index=True)
        _save_registry(registry, registry_path, duplicates)
    logger.info(f"Registro privado: {len(set(ids))} arqueros en estos datos ({len(new_rows)} nuevos)")
    if new_pairs:
        logger.warning(f"{len(new_pairs)} posible(s) duplicado(s) o homónimo(s); revisar la hoja "
              f"'possible_duplicates' y unir con --merge-archers si son la misma persona.")
    return pd.Series(ids)


def merge_archers(registry_path, keep_id, drop_id):
    """Une dos archer_id: drop_id pasa a 'merged' y sus nombres resuelven a keep_id.

    Hay que regenerar Silver/Gold para que los datos usen un único identificador.
    """
    registry = load_registry(registry_path)
    active = set(registry.loc[registry["status"] == "active", "archer_id"])
    if keep_id == drop_id or keep_id not in active or drop_id not in active:
        return False
    mask = registry["archer_id"] == drop_id
    registry.loc[mask, ["status", "merged_into"]] = ["merged", keep_id]
    duplicates = load_possible_duplicates(registry_path)
    pair = ((duplicates["archer_id_a"] == keep_id) & (duplicates["archer_id_b"] == drop_id)) | \
           ((duplicates["archer_id_a"] == drop_id) & (duplicates["archer_id_b"] == keep_id))
    _save_registry(registry, registry_path, duplicates[~pair])
    return True


def dismiss_duplicate(registry_path, id_a, id_b):
    """«Son distintos»: quita el par de la hoja possible_duplicates sin unir nada. Devuelve True si el par estaba."""
    duplicates = load_possible_duplicates(registry_path)
    pair = ((duplicates["archer_id_a"] == id_a) & (duplicates["archer_id_b"] == id_b)) | \
           ((duplicates["archer_id_a"] == id_b) & (duplicates["archer_id_b"] == id_a))
    if not pair.any():
        return False
    _save_registry(load_registry(registry_path), registry_path, duplicates[~pair])
    return True


def pseudonymize_scorecards(scorecards_df, registry_path):
    """Sustituye archer_name por archer_id; después no queda ningún nombre en los datos."""
    out = scorecards_df.copy()
    ids = assign_archer_ids(out["archer_name"], registry_path)
    out.insert(out.columns.get_loc("archer_name"), "archer_id", ids.values)
    return out.drop(columns="archer_name")


def pseudonymize_results(results_df, registry_path):
    """Igual que con las hojas: el mismo nombre normalizado recibe el mismo archer_id."""
    out = results_df.copy()
    licences = out["licence"] if "licence" in out.columns else None
    ids = assign_archer_ids(out["archer_name"], registry_path, licences, out["club_name"])
    out.insert(out.columns.get_loc("archer_name"), "archer_id", ids.values)
    return out.drop(columns=[c for c in ("archer_name", "licence") if c in out.columns])


def archer_name(registry_path, archer_id):
    """Nombre real de un arquero activo, solo para quien el arquero haya autorizado a verlo; vacío si no consta."""
    registry = load_registry(registry_path)
    row = registry[(registry["archer_id"] == archer_id) & (registry["status"] == "active")]
    return row["full_name"].iloc[0] if len(row) else ""


def find_archer_ids(registry_path, query):
    """archer_id que coinciden con un texto: primero nombre exacto (sin importar el orden),
    si no coincidencia parcial. Los nombres unidos (merged) devuelven el arquero conservado."""
    registry = load_registry(registry_path)
    registry = registry[registry["status"].isin(["active", "merged"])].copy()
    registry["target_id"] = registry["archer_id"].where(registry["status"] == "active",
                                                        registry["merged_into"])
    tokens = normalize_name(query).split()
    exact = registry[registry["name_key"].apply(lambda k: sorted(k.split()) == sorted(tokens))]
    if exact["target_id"].nunique() == 1:
        return exact["target_id"].unique().tolist()
    partial = registry[registry["name_key"].apply(lambda k: all(t in k for t in tokens))]
    return partial["target_id"].unique().tolist()


def forget_archer(registry_path, archer_id):
    """Derecho de supresión: borra el nombre (también el de los unidos) pero conserva el número."""
    registry = load_registry(registry_path)
    mask = (registry["archer_id"] == archer_id) | (registry["merged_into"] == archer_id)
    if not (registry["archer_id"] == archer_id).any():
        return False
    registry.loc[mask, ["name_key", "full_name"]] = ""
    registry.loc[mask, "status"] = "erased"
    duplicates = load_possible_duplicates(registry_path)
    in_pair = (duplicates["archer_id_a"] == archer_id) | (duplicates["archer_id_b"] == archer_id)
    duplicates = duplicates[~in_pair]
    _save_registry(registry, registry_path, duplicates)
    return True
