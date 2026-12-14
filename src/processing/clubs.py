"""Apartado 3b - Normalización de clubes y tabla de alias.

El mismo club llega escrito de varias formas (mayúsculas, acentos, espacios, 'CDE' delante). Se
calcula una clave de comparación y cada clave tiene un nombre oficial en club_aliases.xlsx:

- Las claves nuevas se añaden con estado 'propuesto' y como nombre el más "humano" visto
  (mixto con acentos antes que todo en mayúsculas; después el más frecuente).
- La administradora puede cambiar el nombre oficial, poner el estado 'confirmado' o apuntar dos
  claves al mismo nombre (un club que cambió de nombre). El programa no pisa esas ediciones.
- valid_from y valid_to se guardan para anotar cambios de nombre, pero todavía no se aplican
  por fecha: el nombre oficial es el mismo en todas las competiciones.
"""

import re
import unicodedata

import pandas as pd

ALIAS_COLUMNS = ["club_key", "club_name", "status", "variants", "results", "valid_from", "valid_to", "note"]
LEGAL_PREFIXES = {"cde", "cd", "ct", "club", "agrupacion"}      # no cambian la identidad del club


def club_key(name):
    """Clave de comparación: sin acentos, minúsculas, sin puntuación ni prefijos como 'CDE'."""
    text = unicodedata.normalize("NFKD", str(name))
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = re.sub(r"[^a-z0-9 ]", " ", text.replace(".", ""))
    words = text.split()
    while words and words[0] in LEGAL_PREFIXES:
        words = words[1:]
    return " ".join(words)


def _readability(variant, count):
    """Mejor nombre visible: no todo en mayúsculas, con acentos, más frecuente."""
    return (not variant.isupper(), any(unicodedata.combining(c) for c in
                                       unicodedata.normalize("NFD", variant)), count)


def update_alias_table(results_df, path):
    """Añade a club_aliases.xlsx las claves nuevas y devuelve (tabla, nº de claves nuevas)."""
    clubs = results_df["club_name"].dropna().map(lambda c: re.sub(r"\s+", " ", str(c)).strip())
    clubs = clubs[clubs.map(club_key) != ""]
    current = pd.read_excel(path) if path.exists() else pd.DataFrame(columns=ALIAS_COLUMNS)
    rows = []
    for key, group in clubs.groupby(clubs.map(club_key)):
        counts = group.value_counts()
        best = max(counts.index, key=lambda v: _readability(v, counts[v]))
        rows.append({"club_key": key, "club_name": best, "status": "propuesto",
                     "variants": " | ".join(sorted(counts.index)), "results": int(len(group)),
                     "valid_from": None, "valid_to": None, "note": None})
    seen = pd.DataFrame(rows, columns=ALIAS_COLUMNS)
    _propose_merges(seen)
    kept = current.set_index("club_key") if len(current) else pd.DataFrame(columns=ALIAS_COLUMNS[1:])
    new = seen[~seen["club_key"].isin(kept.index)]
    # claves ya conocidas: se actualizan variantes y nº de resultados, no el nombre ni el estado
    for column in ("variants", "results"):
        if len(current):
            current[column] = current["club_key"].map(seen.set_index("club_key")[column]) \
                .fillna(current[column])
    table = pd.concat([current, new], ignore_index=True)[ALIAS_COLUMNS]
    table.to_excel(path, index=False)
    return table, len(new)


def apply_club_aliases(results_df, alias_table):
    """club_name pasa al nombre oficial y el original se conserva en club_name_raw."""
    out = results_df.copy()
    out["club_name_raw"] = out["club_name"]
    official = dict(zip(alias_table["club_key"], alias_table["club_name"]))
    keys = out["club_name"].map(lambda c: club_key(c) if isinstance(c, str) else None)
    out["club_name"] = [official.get(k, c) if k else c for k, c in zip(keys, out["club_name"])]
    return out


def _propose_merges(seen):
    """Propone unir claves que solo difieren en espacios partidos o en un texto cortado del PDF.

    Solo cambia el nombre propuesto (queda 'propuesto' y con nota); el resto de posibles
    coincidencias (siglas, 'Hierro' frente a 'Arco Hierro'...) las decide la administradora.
    """
    flat = seen["club_key"].str.replace(" ", "", regex=False)
    for i, row in seen.iterrows():
        for j, other in seen.iterrows():
            if i == j or other["results"] < row["results"] and flat[j] != flat[i]:
                continue
            same = flat[i] == flat[j] and other["club_key"].count(" ") <= row["club_key"].count(" ")
            cut = len(flat[i]) >= 10 and flat[j] != flat[i] and flat[j].startswith(flat[i])
            if (same and other["results"] >= row["results"] and i != j and
                    row["club_key"].count(" ") > other["club_key"].count(" ")) or cut:
                seen.at[i, "club_name"] = other["club_name"]
                seen.at[i, "note"] = "propuesta de unión: espacios partidos o texto cortado en el PDF"
                break
