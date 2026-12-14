"""Apartado 4 - Base de datos SQLite con las tablas Silver."""

import logging
import sqlite3

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE competitions (
    competition_id INTEGER PRIMARY KEY,
    name           TEXT NOT NULL,
    discipline     TEXT NOT NULL,
    location       TEXT,
    start_date     TEXT,
    end_date       TEXT,
    source         TEXT,
    source_url     TEXT,
    source_file    TEXT,
    registered_at  TEXT
);

CREATE TABLE results (
    result_id      INTEGER PRIMARY KEY,
    competition_id INTEGER NOT NULL REFERENCES competitions (competition_id),
    source_page    INTEGER,
    archer_id      TEXT NOT NULL,
    division_code  TEXT NOT NULL,
    sex_code       TEXT NOT NULL,
    age_class      TEXT NOT NULL,
    position       INTEGER NOT NULL,
    start_target   INTEGER,
    turn_letter    TEXT,
    club_code      TEXT,
    club_name      TEXT,
    club_name_raw  TEXT,
    round1_score   INTEGER,
    round1_rank    INTEGER,
    round2_score   INTEGER,
    round2_rank    INTEGER,
    total_score    INTEGER NOT NULL,
    tiebreak_1            INTEGER,
    tiebreak_2             INTEGER
);

CREATE TABLE scorecards (
    scorecard_id   INTEGER PRIMARY KEY,
    competition_id INTEGER NOT NULL REFERENCES competitions (competition_id),
    source_page    INTEGER,
    archer_id      TEXT NOT NULL,
    region_code    TEXT,
    region_name    TEXT,
    division_code  TEXT NOT NULL,
    sex_code       TEXT NOT NULL,
    target_group   TEXT,
    start_target   INTEGER,
    turn_letter    TEXT,
    has_scores     INTEGER NOT NULL,
    total_score    INTEGER,
    total_n6       INTEGER,
    total_n5       INTEGER
);

CREATE TABLE arrows (
    scorecard_id INTEGER NOT NULL REFERENCES scorecards (scorecard_id),
    row_order    INTEGER NOT NULL,
    target       INTEGER NOT NULL,
    arrow_number INTEGER NOT NULL,
    score_label  TEXT NOT NULL,
    points       INTEGER NOT NULL CHECK (points >= 0),
    PRIMARY KEY (scorecard_id, row_order, arrow_number)
);
"""

# Orden de creación (primero las tablas de las que dependen otras) / Creation order
TABLE_ORDER = ["competitions", "results", "scorecards", "arrows"]


def connect(db_path):
    """Abre la base de datos con las claves foráneas activadas."""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_schema(conn):
    """Recrea las tablas desde cero en cada ejecución (proceso reproducible)."""
    for table in ["gold_target_performance", "gold_scorecard_performance", "gold_results", "gold_archer_clubs",
                  *reversed(TABLE_ORDER)]:
        conn.execute(f"DROP TABLE IF EXISTS {table}")
    conn.executescript(SCHEMA)


def _to_sql_ready(df):
    """Booleanos a 0/1, fechas a texto y nulos de pandas a None."""
    out = df.copy()
    for col in out.columns:
        if out[col].dtype == bool:
            out[col] = out[col].astype(int)
        elif "date" in col:
            out[col] = out[col].astype(str)
    return out.astype(object).where(out.notna(), None)


def load_tables(conn, tables):
    """Carga las tablas Silver y comprueba la integridad referencial."""
    for name in TABLE_ORDER:
        _to_sql_ready(tables[name]).to_sql(name, conn, if_exists="append", index=False)
        logger.info(f"{name}: {len(tables[name])} filas")
    conn.commit()

    violations = conn.execute("PRAGMA foreign_key_check").fetchall()
    if violations:
        raise ValueError(f"Violaciones de claves foráneas: {violations[:5]}")
    logger.info("Integridad referencial - OK")
