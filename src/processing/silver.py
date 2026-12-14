"""Apartado 3 - Capa Silver: tablas limpias con tipos coherentes."""

import logging
import re
import unicodedata

import pandas as pd

from src.utils import save_excel

logger = logging.getLogger(__name__)

CLASS_SEX_PATTERN = re.compile(r"^(?:(?P<age_class>.+) )?(?P<sex>Hombre|Mujer|Mixto)$")

# Palabras del nombre de la competición que indican la modalidad / Discipline keywords
DISCIPLINE_KEYWORDS = {
    "field": r"\bcampo\b",
    "3d": r"\b3d\b",
    "indoor": r"\bsala\b",
    "outdoor": r"\baire libre\b",
}


def detect_discipline(name):
    """Deduce la modalidad del nombre; 'unknown'/'ambiguous' sin adivinar."""
    found = [d for d, pattern in DISCIPLINE_KEYWORDS.items()
             if re.search(pattern, name, re.IGNORECASE)]
    if len(found) == 1:
        return found[0]
    return "unknown" if not found else "ambiguous"


def load_competition_source(sources_table, document):
    """Fila de procedencia del PDF indicado (tabla competition_sources de sources.xlsx)."""
    rows = sources_table[sources_table["document"] == document]
    if rows.empty:
        raise ValueError(f"El documento {document} no está registrado en competition_sources.")
    return rows.iloc[0]


def build_competitions(competition_lines, source_info, competition_id):
    """Tabla de competiciones (los datos están repetidos en cada hoja)."""
    if len(competition_lines) != 1:
        raise ValueError(f"Se esperaba una sola competición y hay {len(competition_lines)}.")

    name, place_line = next(iter(competition_lines))
    match = re.fullmatch(r"(.+), Del (\d{2}-\d{2}-\d{4}) al (\d{2}-\d{2}-\d{4})", place_line)
    if not match:
        raise ValueError(f"Formato de lugar y fechas inesperado: {place_line!r}")
    location, start_raw, end_raw = match.groups()

    return pd.DataFrame([{
        "competition_id": competition_id,
        "name": name,
        "discipline": detect_discipline(name),
        "location": location,
        "start_date": pd.to_datetime(start_raw, format="%d-%m-%Y").date(),
        "end_date": pd.to_datetime(end_raw, format="%d-%m-%Y").date(),
        "source": source_info["source"],
        "source_url": source_info["url"],
        "source_file": source_info["document"],
        "registered_at": source_info["retrieved_at"],
    }])


DIVISION_CODES = {"Recurvo": "R", "Compuesto": "C", "Desnudo": "B", "Tradicional": "T",
                  "Longbow": "L", "Long Bow": "L",     # mismos códigos que en las hojas de puntuación
                  "Arco & Salud": "AS"}
RESULT_COLUMNS = ["competition_id", "source_page", "archer_id", "division_code", "sex_code",
                  "age_class", "position", "start_target", "turn_letter", "club_code",
                  "club_name", "round1_score", "round1_rank", "round2_score", "round2_rank",
                  "total_score", "tiebreak_1", "tiebreak_2", "club_name_raw"]
SCORECARD_COLUMNS = ["scorecard_id", "competition_id", "source_page", "archer_id", "region_code",
                     "region_name", "division_code", "sex_code", "target_group", "start_target",
                     "turn_letter", "has_scores", "total_score", "total_n6", "total_n5"]
ARROW_COLUMNS = ["scorecard_id", "row_order", "target", "arrow_number", "score_label", "points"]
SEX_CODES = {"Hombre": "M", "Mujer": "W", "Mixto": "X"}


def build_results_competition(competition_lines, competition_id, source_file, registered_at,
                              source="PDF de resultados (Archery Reg)", source_url=None):
    """Fila de competición a partir de la cabecera de un PDF de resultados."""
    if len(competition_lines) != 1:
        raise ValueError(f"Se esperaba una sola competición y hay {len(competition_lines)}.")
    header = next(iter(competition_lines))
    if len(header) == 3:                       # Archery Reg: (nombre, lugar, fecha ISO)
        name, venue, date_iso = header
        date = pd.Timestamp(date_iso).date() if date_iso else None     # None: el PDF no la indica
        return {"competition_id": competition_id, "name": name,
                "discipline": detect_discipline(name), "location": venue,
                "start_date": date, "end_date": date, "source": source,
                "source_url": source_url, "source_file": source_file, "registered_at": registered_at}
    name, organizer, venue, place_date = header
    match = re.fullmatch(r"(.+), (\d{2}-\d{2}-\d{4})", place_date)
    if not match:
        raise ValueError(f"Formato de lugar y fecha inesperado: {place_date!r}")
    city, date_raw = match.groups()
    date = pd.to_datetime(date_raw, format="%d-%m-%Y").date()
    return {"competition_id": competition_id, "name": name,
            "discipline": detect_discipline(name), "location": f"{venue}, {city}",
            "start_date": date, "end_date": date, "source": "PDF de resultados",
            "source_url": None, "source_file": source_file, "registered_at": registered_at}


def normalize_age_class(name):
    """Unifica la escritura de la clase de edad entre fuentes (acentos, mayúsculas, 'Sub15'); no cambia su significado."""
    text = unicodedata.normalize("NFKD", str(name))
    text = "".join(c for c in text if not unicodedata.combining(c)).strip().title()
    return re.sub(r"^(?:Sub ?|U)(\d+)$", r"Sub \1", text)       # Sub15 = U15 = Sub 15


def build_results(results_df, competition_id):
    """Tabla de resultados oficiales: división, sexo y clase de edad separados."""
    df = results_df.copy()
    if "scored" in df.columns:                 # sin puntuación (no presentado): no entra en resultados
        df = df[df["scored"]].copy()
    for column in ["start_target", "turn_letter", "club_code", "round1_rank", "round2_rank"]:
        if column not in df.columns:
            df[column] = None                  # columnas que no existen en todos los formatos
    parts = df["class_sex"].str.extract(CLASS_SEX_PATTERN)
    if parts["sex"].isna().any() or not df["division_name"].isin(DIVISION_CODES).all():
        raise ValueError("Hay divisiones o sexos con un formato inesperado.")
    df["division_code"] = df["division_name"].map(DIVISION_CODES)
    df["sex_code"] = parts["sex"].map(SEX_CODES)
    df["age_class"] = parts["age_class"].fillna("General").map(normalize_age_class)
    df["competition_id"] = competition_id
    out = df[["competition_id", "source_page", "archer_name", "division_code", "sex_code",
              "age_class", "position", "start_target", "turn_letter", "club_code",
              "club_name", "round1_score", "round1_rank", "round2_score", "round2_rank",
              "total_score", "tiebreak_1", "tiebreak_2"]].copy()
    if "licence" in df.columns:               # solo para identificar al arquero; se elimina al seudonimizar
        out["licence"] = df["licence"]
    integers = ["position", "start_target", "round1_score", "round1_rank", "round2_score",
                "round2_rank", "total_score", "tiebreak_1", "tiebreak_2"]
    out[integers] = out[integers].apply(pd.to_numeric).astype("Int64")   # enteros con nulos
    return out


def build_scorecards(headers_df, competition_id, first_scorecard_id):
    """Tabla de hojas: id propio, región separada, diana de salida y turno."""
    df = headers_df.copy()
    df.insert(0, "scorecard_id", range(first_scorecard_id, first_scorecard_id + len(df)))
    df["competition_id"] = competition_id

    # Región "PVA -País Vasco" -> código y nombre
    if not df["region"].str.fullmatch(r"[A-Z]{3} -.+").all():
        raise ValueError("Hay regiones con un formato inesperado.")
    region_parts = df["region"].str.split(" -", n=1, expand=True)
    df["region_code"], df["region_name"] = region_parts[0], region_parts[1]

    # target_group "1B" o "24bis-C" -> diana de salida (1, 24) y turno (B, C)
    group_parts = df["target_group"].str.extract(r"^(\d+)(?:bis)?-?([A-D])$")
    if group_parts.isna().any().any():
        raise ValueError("Hay valores de target_group con un formato inesperado.")
    df["start_target"] = pd.to_numeric(group_parts[0]).astype("Int64")
    df["turn_letter"] = group_parts[1]

    df = df.rename(columns={"archer": "archer_name", "page": "source_page",
                            "sheet_total": "total_score", "sheet_n6": "total_n6",
                            "sheet_n5": "total_n5"})
    count_cols = ["total_score", "total_n6", "total_n5"]
    df[count_cols] = df[count_cols].astype("Int64")     # enteros que admiten nulos

    # scorecard_code no se conserva: incluye un número no verificado que podría identificar
    return df[["scorecard_id", "competition_id", "source_page", "archer_name",
               "region_code", "region_name", "division_code", "sex_code",
               "target_group", "start_target", "turn_letter",
               "has_scores", "total_score", "total_n6", "total_n5"]]


def build_arrows(arrows_df, scorecards_df):
    """Tabla de flechas en formato largo: una fila por flecha."""
    page_to_id = scorecards_df.set_index("source_page")["scorecard_id"]

    long_df = arrows_df.melt(id_vars=["page", "row_order", "target"],
                             value_vars=["arrow_1", "arrow_2", "arrow_3"],
                             var_name="arrow_col", value_name="raw_value")
    long_df["arrow_number"] = long_df["arrow_col"].str[-1].astype(int)
    long_df["scorecard_id"] = long_df["page"].map(page_to_id)
    long_df["score_label"] = long_df["raw_value"]                              # "1"-"6", "M" o "X"
    long_df["points"] = long_df["raw_value"].replace({"M": "0", "X": "10"}).astype(int)   # M = 0, X = 10

    return (long_df.sort_values(["scorecard_id", "row_order", "arrow_number"])
            [["scorecard_id", "row_order", "target", "arrow_number", "score_label", "points"]]
            .reset_index(drop=True))


def validate_silver(scorecards_df, arrows_silver_df):
    """Comprueba que no se ha perdido información; lanza ValueError si falla."""
    problems = []
    n_scored = int(scorecards_df["has_scores"].sum())

    # Cada hoja con puntuaciones: 3 flechas por diana, y el mismo nº de dianas que el resto
    # de su competición (puede ser 24, 20...)
    per_sheet = arrows_silver_df.groupby("scorecard_id").agg(
        targets=("target", "nunique"), arrows=("points", "size")).reset_index()
    per_sheet = per_sheet.merge(scorecards_df[["scorecard_id", "competition_id"]], on="scorecard_id")
    if len(per_sheet) != n_scored:
        problems.append("hay hojas con puntuaciones sin flechas")
    if (per_sheet["arrows"] != per_sheet["targets"] * 3).any():
        problems.append("hay hojas sin 3 flechas por diana")
    if (per_sheet.groupby("competition_id")["targets"].nunique() > 1).any():
        problems.append("hay competiciones con hojas de distinto nº de dianas")
    if arrows_silver_df.isna().any().any():
        problems.append("hay valores nulos en las flechas")

    # La diana de salida debe coincidir con la primera diana tirada
    first = arrows_silver_df.loc[arrows_silver_df["row_order"] == 1, ["scorecard_id", "target"]]
    first = first.merge(scorecards_df[["scorecard_id", "start_target"]], on="scorecard_id")
    if not (first["target"] == first["start_target"]).all():
        problems.append("start_target no coincide con la primera diana tirada")

    # Total de cada hoja recalculado con las flechas
    computed = arrows_silver_df.groupby("scorecard_id")["points"].sum()
    printed = scorecards_df.set_index("scorecard_id").loc[computed.index, "total_score"]
    if not (computed == printed).all():
        problems.append("totales recalculados distintos de los impresos")

    if problems:
        raise ValueError("Validación Silver fallida: " + "; ".join(problems))
    targets_by_competition = per_sheet.groupby("competition_id")["targets"].first()
    detail = ", ".join(f"competición {c}: {t} dianas" for c, t in targets_by_competition.items())
    logger.info(f"Flechas: {len(arrows_silver_df)} ({n_scored} hojas; {detail}) - OK")
    logger.info("Sin nulos, diana de salida y totales recalculados - OK")


def save_silver(tables, silver_dir):
    """Guarda las tablas Silver en un único Excel, una hoja por tabla."""
    save_excel(tables, silver_dir / "silver_tables.xlsx")
