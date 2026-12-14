"""Apartado 1d - Datos de referencia: listado de clubes y de arqueros con licencia (Excel).

Contiene datos personales (nombre, licencia, club): se guarda y se procesa solo en
data/private/ (fuera del repositorio). Este módulo:

1. Carga las hojas "Clubes" y "Arqueros" y las deja con columnas limpias.
2. Revisa nulos, repeticiones y licencias raras, y lo deja en una hoja "issues".
3. Agrupa las filas de la misma persona aunque tenga varias licencias (licencia nacional de la
   RFETA + autonómica gallega, provisional de otras comunidades que luego se sustituye por la
   oficial) y separa a los homónimos dudosos para revisarlos a mano.

El número de licencia no indica de qué tipo es (no hay rangos): las licencias de una misma
persona se unen por nombre + club y las dudas se revisan a mano.
"""

import logging
import difflib
import re

import pandas as pd

from src.security.pseudonyms import canonical_key, normalize_name
from src.utils import save_excel

logger = logging.getLogger(__name__)

ARCHER_COLUMNS = ["clase", "licencia", "apellidos", "nombre", "nombre_completo", "club", "comunidad"]
CLUB_COLUMNS = ["licencia", "estado", "nombre", "provincia", "federacion"]

MAX_VALID_LICENCE = 999_998         # 999999 y números mayores parecen valores de relleno
OPT_OUT_MARKER = "NO PUBLICAR"       # el propio listado marca a quien pidió no figurar

# Clase = división + categoría de edad + sexo (p. ej. RSH = recurvo, senior, hombre)
CLASS_PATTERN = re.compile(r"^([A-Z])([A-Z])([HM])$")
DIVISION_LETTERS = {"R": "R", "C": "C", "B": "B", "T": "T", "L": "L"}    # códigos ya usados
SEX_LETTERS = {"H": "M", "M": "W"}                                       # mismos que Silver


def load_reference(xlsx_path):
    """Lee las dos hojas del Excel; devuelve (clubes, arqueros) con columnas en minúsculas."""
    archers = pd.read_excel(xlsx_path, sheet_name="Arqueros", dtype=str)
    if archers.shape[1] != len(ARCHER_COLUMNS):
        raise ValueError(f"La hoja Arqueros debe tener {len(ARCHER_COLUMNS)} columnas.")
    archers.columns = ARCHER_COLUMNS
    # La hoja Clubes empieza con dos filas de título antes de las cabeceras reales
    clubs = pd.read_excel(xlsx_path, sheet_name="Clubes", dtype=str, header=None, skiprows=2)
    clubs.columns = CLUB_COLUMNS
    return clubs, archers


def clean_clubs(clubs):
    """Clubes con nombre (las filas sin nombre son números de licencia sin asignar)."""
    out = clubs.copy()
    for column in out.columns:
        out[column] = out[column].astype("string").str.strip()
    unassigned = int(out["nombre"].isna().sum())
    out = out[out["nombre"].notna()].copy()
    out["active"] = out["estado"].map({"1": True, "0": False})
    out["name_key"] = out["nombre"].map(normalize_name)
    return out.drop(columns="estado").reset_index(drop=True), unassigned


def licence_status(number):
    """'valida' si es un número usable; 'invalida' si falta, no es numérico o es de relleno."""
    if number is None or pd.isna(number) or number < 1 or number > MAX_VALID_LICENCE:
        return "invalida"
    return "valida"


def clean_archers(archers):
    """Columnas normalizadas, licencia numérica, tipo de licencia y clase desglosada."""
    out = archers.copy()
    for column in out.columns:
        out[column] = out[column].astype("string").str.strip()
    out["licence_raw"] = out["licencia"]
    out["licence"] = pd.to_numeric(out["licencia"], errors="coerce")
    out["licence_status"] = out["licence"].map(licence_status)
    out["club_key"] = out["club"].map(lambda v: normalize_name(v) if pd.notna(v) else None)
    out["name_key"] = [canonical_key(f"{a} {n}") if pd.notna(n) else None
                       for a, n in zip(out["apellidos"], out["nombre"])]
    parts = out["clase"].str.extract(CLASS_PATTERN)
    out["division_code"] = parts[0].map(DIVISION_LETTERS)         # None si no es R/C/B/T/L
    out["age_letter"] = parts[1]                                  # sin interpretar: falta la leyenda
    out["sex_code"] = parts[2].map(SEX_LETTERS)
    out["opt_out"] = out["apellidos"].str.contains(OPT_OUT_MARKER, na=False)
    return out


def find_issues(archers):
    """Tabla de incidencias (una fila por problema y fila de origen) y su recuento."""
    rows = []

    def add(mask, issue):
        for index in archers.index[mask]:
            rows.append({"row": index + 2, "issue": issue})      # +2: cabecera de Excel

    add(archers["licence_raw"].isna(), "licencia vacía")
    add(archers["licence_raw"].notna() & archers["licence"].isna(), "licencia no numérica")
    add(archers["licence_status"].eq("invalida") & archers["licence"].notna(),
        "licencia fuera de rango")
    add(archers["nombre"].isna(), "nombre vacío")
    add(archers["club"].isna(), "club vacío")
    add(archers["comunidad"].isna(), "comunidad vacía")
    add(archers["clase"].isna() | (archers["clase"].notna() & archers["division_code"].isna()
                                   & ~archers["clase"].str.match(CLASS_PATTERN, na=False)),
        "clase con formato no estándar")
    add(archers["opt_out"], "pidió no publicar sus datos")
    add(archers.duplicated(keep="first"), "fila totalmente repetida")

    # Una licencia compartida por nombres distintos: errata de escritura o conflicto real
    with_licence = archers[archers["licence"].notna()]
    for number, group in with_licence.groupby("licence"):
        names = group["name_key"].dropna().unique()
        if len(names) > 1:
            similar = difflib.SequenceMatcher(None, names[0], names[1]).ratio() >= 0.85
            kind = "misma licencia con nombre casi igual (errata)" if similar \
                else "misma licencia con personas distintas (conflicto)"
            for index in group.index:
                rows.append({"row": index + 2, "issue": kind})
    issues = pd.DataFrame(rows, columns=["row", "issue"])
    return issues, issues["issue"].value_counts().to_dict()


def group_people(archers):
    """Agrupa filas de la misma persona (nombre igual) y reparte las licencias.

    Se une a dos filas con el mismo nombre si comparten licencia o el mismo club.
        distinto o el mismo club. Dos filas con el mismo nombre que no cumplen nada de eso quedan
    como personas distintas (posibles homónimos: pueden ser también un cambio de club).
    Devuelve (filas con person_id, tabla de personas).
    """
    valid = archers[archers["name_key"].notna() & ~archers["opt_out"]].copy()
    person_of = {}
    next_person = 1
    for _, group in valid.groupby("name_key"):
        rows = list(group.itertuples())
        parent = {r.Index: r.Index for r in rows}

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for i, a in enumerate(rows):
            for b in rows[i + 1:]:
                same_licence = bool(pd.notna(a.licence) and pd.notna(b.licence) and a.licence == b.licence)
                same_club = bool(pd.notna(a.club_key) and pd.notna(b.club_key) and a.club_key == b.club_key)
                if same_licence or same_club:
                    parent[find(a.Index)] = find(b.Index)
        roots = {}
        for r in rows:
            root = find(r.Index)
            if root not in roots:
                roots[root] = next_person
                next_person += 1
            person_of[r.Index] = roots[root]
    valid["person_id"] = pd.Series(person_of)

    people = []
    for person_id, group in valid.groupby("person_id"):
        licences = group.dropna(subset=["licence"])
        distinct = licences.drop_duplicates("licence")
        same_name_elsewhere = (valid["name_key"] == group["name_key"].iloc[0]).sum() > len(group)
        people.append({
            "person_id": person_id, "name_key": group["name_key"].iloc[0],
            "licences": ", ".join(str(int(n)) for n in distinct["licence"]),
            "n_licences": len(distinct), "clubs": " | ".join(group["club"].dropna().unique()),
            "communities": " | ".join(group["comunidad"].dropna().unique()),
            "review": "varias licencias (confirmar que es la misma persona)" if len(distinct) > 1 else
                      "mismo nombre en otra persona (posible homónimo)" if same_name_elsewhere else ""})
    return valid, pd.DataFrame(people)


def reidentification_risk(archers, columns=("club_key", "clase", "comunidad"), k=3):
    """Cuántos arqueros son únicos o están en grupos menores que k según las columnas dadas.

    Mide el riesgo de reconocer a alguien por una tabla derivada sin nombre (k-anonimato).
    """
    sizes = archers.groupby(list(columns), dropna=False)["name_key"].transform("size")
    return {"arqueros": len(archers), "únicos": int((sizes == 1).sum()),
            f"en grupos menores de {k}": int((sizes < k).sum())}


def build_reference(xlsx_path, out_path):
    """Carga, limpia, revisa y guarda las tablas de referencia (en data/private/)."""
    clubs_raw, archers_raw = load_reference(xlsx_path)
    clubs, unassigned = clean_clubs(clubs_raw)
    archers = clean_archers(archers_raw)
    issues, summary = find_issues(archers)
    archers_people, people = group_people(archers)

    logger.info(f"Clubes: {len(clubs)} con nombre ({unassigned} números sin asignar); "
          f"{int(clubs['active'].sum())} activos")
    logger.info(f"Arqueros: {len(archers)} filas; {len(people)} personas; "
          f"{int((people['n_licences'] > 1).sum())} con más de una licencia")
    for issue, count in summary.items():
        logger.info(f"{issue}: {count}")
    logger.info(f"Personas a revisar a mano: {int((people['review'] != '').sum())}")
    logger.warning("  Riesgo de reconocer por club + clase + comunidad:",
          reidentification_risk(archers))

    save_excel({"clubs": clubs, "archers": archers, "archers_people": archers_people,
                "people": people, "issues": issues}, out_path)
    return clubs, archers_people, people, issues
