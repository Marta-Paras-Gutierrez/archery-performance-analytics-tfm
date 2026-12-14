"""Archery Performance Analytics - ejecuta el flujo completo.

Uso:
    python main.py                        procesa todos los PDF de data/raw/ (el tipo de cada uno
                                          se detecta por su contenido, da igual el nombre)
    python main.py "ruta/a/carpeta"       procesa los PDF de otra carpeta
    python main.py --demo                 demostración con los PDF ficticios de data_demo/raw/
                                          (todo se guarda en data_demo/, no toca data/)
    python main.py --archer "Nombre"      además muestra la ficha de un arquero
    python main.py --archer-id ABC-0001   ficha por identificador (no usa el nombre)
    python main.py --merge-archers ABC-0001 ABC-0002   une dos identificadores (la misma persona)
    python main.py --ml                   además ejecuta el experimento de Machine Learning (entrega 3)
    python main.py --load-reference RUTA.xlsx   revisa el Excel de clubes y arqueros (licencias)
    python main.py --download-rulebook    además descarga el Book 2 de World Archery
    python main.py --verbose              muestra también el detalle (todo queda en logs/tfm.log)
"""

import argparse
import logging
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

# El modo demostración debe fijarse antes de importar la configuración
if "--demo" in sys.argv:
    os.environ["ARCHERY_DEMO"] = "1"

from src.log import setup_logging  # noqa: E402

setup_logging(verbose="--verbose" in sys.argv)

# La comprobación de librerías se hace antes de importar los módulos que las usan
from src.config import (ALIASES_PATH, DATES_PATH, DB_PATH, DEMO, GOLD_DIR, LEGACY_SOURCES_CSV, NOT_LOADED_PATH,  # noqa: E402
                        PRIVATE_DIR, RAW_DIR, REGISTRY_PATH, SILVER_DIR, SOURCES_PATH, check_libraries, create_folders)

check_libraries()

from src.analysis.gold import (archer_club_history, archer_profile, archer_results,  # noqa: E402
                               build_gold, save_gold, validate_gold)
from src.data.database import connect, create_schema, load_tables                   # noqa: E402
from src.data.inbox import (ACCUMULATED, ARCHERYREG, BRACKETS, FEDERATION, REFERENCE, RESULTS,  # noqa: E402
                            SCORECARDS, scan_inbox)
from src.data.reference import build_reference                                      # noqa: E402
from src.data.read_archeryreg import read_archeryreg                                 # noqa: E402
from src.data.read_federation import (SKIP_MARK, read_federation_pdfs,              # noqa: E402
                                      write_dates_template)
from src.data.read_results import read_results                                      # noqa: E402
from src.data.read_scorecards import read_scorecards                                # noqa: E402
from src.data.sources import (build_competition_sources, build_source_tables,       # noqa: E402
                              download_rulebook, save_sources, FEDERATION_RESULTS_URL)
from src.processing.clubs import apply_club_aliases, update_alias_table           # noqa: E402
from src.processing.quality_checks import (print_quality_report, run_quality_checks,  # noqa: E402
                                           run_results_checks)
from src.processing.silver import (ARROW_COLUMNS, RESULT_COLUMNS, SCORECARD_COLUMNS,  # noqa: E402
                                   build_arrows, build_competitions, build_results,
                                   build_results_competition, build_scorecards, detect_discipline,
                                   load_competition_source, save_silver, validate_silver)
from src.utils import save_excel                                                    # noqa: E402
from src.security.pseudonyms import (find_archer_ids, merge_archers,                 # noqa: E402
                                     pseudonymize_results, pseudonymize_scorecards)

logger = logging.getLogger(__name__)

# Errores al interpretar un PDF con un formato que no se esperaba
READ_ERRORS = (ValueError, IndexError, KeyError)


def parse_arguments():
    parser = argparse.ArgumentParser(description="Flujo Raw -> Silver -> Gold de hojas de puntuación.")
    parser.add_argument("folder", nargs="?", default=str(RAW_DIR),
                        help="carpeta con los PDF (por defecto data/raw/)")
    parser.add_argument("--demo", action="store_true",
                        help="procesar los PDF ficticios de data_demo/raw/ y guardar todo en data_demo/")
    parser.add_argument("--archer", help="nombre (o parte) de un arquero para mostrar su ficha")
    parser.add_argument("--archer-id", help="identificador del arquero (p. ej. ABC-0001)")
    parser.add_argument("--merge-archers", nargs=2, metavar=("CONSERVAR", "UNIR"),
                        help="unir dos identificadores de la misma persona (se conserva el primero)")
    parser.add_argument("--ml", action="store_true",
                        help="ejecutar el experimento de Machine Learning (necesita scikit-learn)")
    parser.add_argument("--load-reference", metavar="EXCEL",
                        help="revisar el Excel de clubes y arqueros y guardarlo en data/private/")
    parser.add_argument("--verbose", action="store_true",
                        help="mostrar también el detalle (cada comprobación superada); siempre queda en logs/tfm.log")
    parser.add_argument("--download-rulebook", action="store_true",
                        help="descargar el Book 2 de World Archery a data/raw/")
    return parser.parse_args()


def show_profile(conn, archer_id):
    """Imprime la ficha de un arquero (solo su identificador, nunca el nombre)."""
    result = archer_profile(conn, archer_id)
    official = archer_results(conn, archer_id)
    if result is None and official.empty:
        print(f"No hay resultados para {archer_id}.")
        return

    if not official.empty:
        print("Resultados oficiales (de más antiguo a más reciente):")
        print(official.to_string(index=False))
    if result is None:
        return
    profile, by_target = result
    print("\nHojas de puntuación (de más antigua a más reciente):")
    print("  Nota: las hojas de campo no indican la edad; las comparaciones con el grupo son por "
          "división y sexo, con la clase de edad sin confirmar.")
    print(profile.drop(columns="scorecard_id").to_string(index=False))
    scope = "" if len(profile) == 1 else f" ({profile.iloc[-1]['competition']}, la más reciente)"
    print(f"\nDianas con mejor resultado respecto al grupo{scope}:")
    print(by_target.nlargest(3, "diff_vs_group").to_string(index=False))
    print(f"\nDianas con peor resultado respecto al grupo{scope}:")
    print(by_target.nsmallest(3, "diff_vs_group").to_string(index=False))


def resolve_archer(args):
    """Devuelve el archer_id pedido o None si no se puede determinar uno solo."""
    if args.archer_id:
        return args.archer_id
    ids = find_archer_ids(REGISTRY_PATH, args.archer)
    if not ids:
        logger.warning("No se encontró ningún arquero con ese nombre.")
        return None
    if len(ids) > 1:
        # Con varias coincidencias no se muestran datos de nadie
        logger.warning(f"Hay {len(ids)} coincidencias; escribir el nombre completo "
              "(apellidos y nombre) o usar --archer-id.")
        return None
    return ids[0]


def read_inputs(found, excluded):
    """Lee todos los PDF reconocidos; un PDF que falla se excluye y el resto continúa."""
    scorecard_inputs, result_inputs = [], []
    for path in found[SCORECARDS]:
        try:
            headers_df, arrows_df, lines = read_scorecards(path)
        except READ_ERRORS as error:
            excluded.append((path.name, f"no se pudo leer: {error}"))
            continue
        scorecard_inputs.append({"path": path, "headers": headers_df, "arrows": arrows_df,
                                 "lines": lines})
        logger.info(f"Hojas de puntuación: {path.name} - {len(headers_df)} hojas "
              f"({int(headers_df['has_scores'].sum())} con puntuaciones), {len(arrows_df)} filas de dianas")
    for path in found[RESULTS] + found[ARCHERYREG]:
        reader = read_archeryreg if path in found[ARCHERYREG] else read_results
        try:
            df, lines, unparsed = reader(path)
        except READ_ERRORS as error:
            excluded.append((path.name, f"no se pudo leer: {error}"))
            continue
        result_inputs.append({"path": path, "df": df, "lines": lines, "unparsed": unparsed})
        logger.info(f"Resultados: {path.name} - {len(df)} arqueros")

    if found[FEDERATION]:                       # Federación Cántabra (sala, aire libre manual, 3D)
        clubs_seen = [club for item in result_inputs for club in item["df"]["club_name"].dropna()]
        try:
            fed_inputs, notices, missing_dates = read_federation_pdfs(
                found[FEDERATION], found[ACCUMULATED], DATES_PATH, clubs_seen)
        except READ_ERRORS as error:
            excluded.extend((p.name, f"no se pudo leer: {error}") for p in found[FEDERATION])
            return scorecard_inputs, result_inputs
        for item in fed_inputs:
            item["source"] = "PDF de resultados (Federación Cántabra)"
            item["source_url"] = FEDERATION_RESULTS_URL
            result_inputs.append(item)
            logger.info(f"Resultados (Federación): {item['path'].name} - {len(item['df'])} arqueros, "
                  f"{len(item['skipped'])} filas no cargadas")
        for notice in notices:                  # informativo si todo cuadra; aviso si hay diferencias o filas sin emparejar
            filled = re.search(r"en (\d+) de (\d+) filas", notice)
            problem = (" distintos" in notice and "0 distintos" not in notice) or bool(filled and filled.group(1) != filled.group(2))
            logger.log(logging.WARNING if problem else logging.INFO, notice)
        if missing_dates:
            added = write_dates_template(DATES_PATH, missing_dates)
            logger.warning(f"{len(missing_dates)} competiciones sin fecha en el PDF; se cargan sin fecha. "
                  f"Rellenar {DATES_PATH.name} ({len(added)} filas nuevas) y volver a ejecutar.")
    return scorecard_inputs, result_inputs


def check_inputs(scorecard_inputs, result_inputs, excluded):
    """Comprobaciones de calidad por archivo; devuelve solo los archivos que las superan."""
    ok_scorecards, ok_results = [], []
    for item in scorecard_inputs:
        logger.info(f"{item['path'].name}:")
        checks = run_quality_checks(item["headers"], item["arrows"])
        print_quality_report(checks)
        failed = [name for name, problems in checks.items() if problems]
        if failed:
            excluded.append((item["path"].name, "comprobaciones fallidas: " + "; ".join(failed)))
        else:
            ok_scorecards.append(item)
    for item in result_inputs:
        logger.info(f"{item['path'].name}:")
        discipline = detect_discipline(next(iter(item["lines"]))[0])     # nombre de la competición
        checks = run_results_checks(item["df"], item["unparsed"], discipline)
        print_quality_report(checks)
        if item.get("skipped"):
            logger.info(f"Filas no cargadas: {len(item['skipped'])} (motivo en {NOT_LOADED_PATH.name})")
        failed = [name for name, problems in checks.items() if problems]
        if failed:
            excluded.append((item["path"].name, "comprobaciones fallidas: " + "; ".join(failed)))
        else:
            ok_results.append(item)
    return ok_scorecards, ok_results


def build_silver_tables(scorecard_inputs, result_inputs, sources_table):
    """Tablas Silver de todas las competiciones; cada PDF recibe su competition_id (1, 2, 3...)."""
    competition_id, first_scorecard_id = 1, 1
    competition_rows, scorecard_parts, arrow_parts = [], [], []

    for item in scorecard_inputs:
        source_info = load_competition_source(sources_table, item["path"].name)
        competition_rows.append(build_competitions(item["lines"], source_info, competition_id))
        scorecards = build_scorecards(item["headers"], competition_id, first_scorecard_id)
        arrow_parts.append(build_arrows(item["arrows"], scorecards))
        scorecard_parts.append(scorecards)
        competition_id += 1
        first_scorecard_id += len(scorecards)

    if scorecard_parts:
        scorecards_df = pseudonymize_scorecards(pd.concat(scorecard_parts, ignore_index=True),
                                                REGISTRY_PATH)
        arrows_df = pd.concat(arrow_parts, ignore_index=True)
        validate_silver(scorecards_df, arrows_df)
    else:
        scorecards_df = pd.DataFrame(columns=SCORECARD_COLUMNS)
        arrows_df = pd.DataFrame(columns=ARROW_COLUMNS)

    registered_at = datetime.now(timezone.utc).isoformat()
    result_parts = []
    for item in result_inputs:
        competition_rows.append(pd.DataFrame([build_results_competition(
            item["lines"], competition_id, item["path"].name, registered_at,
            item.get("source", "PDF de resultados (Archery Reg)"), item.get("source_url"))]))
        result_parts.append(build_results(item["df"], competition_id))
        competition_id += 1
    if result_parts:
        results_df = pd.concat(result_parts, ignore_index=True)
        alias_table, new_aliases = update_alias_table(results_df, ALIASES_PATH)
        logger.info(f"Clubes: {len(alias_table)} nombres oficiales en {ALIASES_PATH.name} "
              f"({new_aliases} nuevos 'propuesto'; revisar)")
        results_df = pseudonymize_results(apply_club_aliases(results_df, alias_table), REGISTRY_PATH)
    else:
        results_df = pd.DataFrame(columns=RESULT_COLUMNS)
    results_df.insert(0, "result_id", range(1, len(results_df) + 1))

    return {"competitions": pd.concat(competition_rows, ignore_index=True), "results": results_df,
            "scorecards": scorecards_df, "arrows": arrows_df}


def main():
    args = parse_arguments()
    folder = Path(args.folder)
    create_folders()
    if args.load_reference:
        if not Path(args.load_reference).exists():
            raise SystemExit(f"No existe el archivo {args.load_reference}. Indica la ruta real del Excel de referencia.")
        logger.info("Revisión del listado de clubes y arqueros")
        build_reference(Path(args.load_reference), PRIVATE_DIR / "reference_archers.xlsx")
        return
    if args.merge_archers:
        keep_id, drop_id = args.merge_archers
        if merge_archers(REGISTRY_PATH, keep_id, drop_id):
            logger.info(f"{drop_id} unido a {keep_id}. Ejecutar de nuevo main.py para regenerar los datos.")
        else:
            logger.error("No se pudo unir: los dos identificadores deben existir, estar activos y ser distintos.")
        return
    if not folder.exists():
        raise SystemExit(f"No existe la carpeta {folder}. Si es un nombre con espacios, escríbelo entre comillas, "
                         'por ejemplo: python main.py --archer "Prieto Gorricho"')
    if (args.archer or args.archer_id) and DB_PATH.exists():
        # Consulta: se lee la base que ya existe; no hace falta volver a leer los PDF (python main.py la regenera)
        archer_id = resolve_archer(args)
        if archer_id:
            conn = connect(DB_PATH)
            print(f"\nFicha de {archer_id}")
            show_profile(conn, archer_id)
            conn.close()
        return
    if DEMO and not any(RAW_DIR.rglob("*.pdf")):
        raise SystemExit(f"No hay PDF de demostración en {RAW_DIR}. "
                         "Generarlos con: python tools/make_demo_pdfs.py")

    logger.info("[1/6] Lectura de los PDF (Raw)")
    found = scan_inbox(folder)
    excluded = [(path.name, "formato no reconocido (ni hoja de puntuación ni resultados)")
                for path in found["other"]]
    excluded += [(path.name, "eliminatorias/equipos: formato reconocido, lector pendiente (extra)")
                 for path in found[BRACKETS]]
    for path in found[REFERENCE]:
        logger.info(f"Documento de referencia (no es un resultado): {path.name}")
    for path in found[ACCUMULATED]:
        logger.info(f"Liga acumulada (sirve para validar las tiradas, no se carga): {path.name}")
    scorecard_inputs, result_inputs = read_inputs(found, excluded)

    logger.info("[2/6] Comprobaciones de calidad")
    scorecard_inputs, result_inputs = check_inputs(scorecard_inputs, result_inputs, excluded)
    not_loaded = [{"file": item["path"].name, "row": row.replace(SKIP_MARK, "")}
                  for item in result_inputs for row in item.get("skipped", [])]
    if not_loaded:                       # tiene nombres: va a la carpeta privada, fuera del repositorio
        save_excel({"filas_no_cargadas": pd.DataFrame(not_loaded)}, NOT_LOADED_PATH)
    for name, reason in excluded:
        logger.warning(f"EXCLUIDO {name}: {reason}")
    if not scorecard_inputs and not result_inputs:
        raise SystemExit(f"No hay ningún PDF válido en {folder}.")

    logger.info("[3/6] Registro de fuentes")
    source_tables = build_source_tables()
    source_tables["competition_sources"] = build_competition_sources(
        SOURCES_PATH, LEGACY_SOURCES_CSV,
        [(next(iter(item["lines"]))[0], item["path"], len(item["headers"]))
         for item in scorecard_inputs])
    save_sources(source_tables, SOURCES_PATH)
    if args.download_rulebook:
        download_rulebook(source_tables["rulebooks"], "Book 2 - Events", RAW_DIR)

    logger.info("[4/6] Capa Silver")
    tables = build_silver_tables(scorecard_inputs, result_inputs,
                                 source_tables["competition_sources"])
    save_silver(tables, SILVER_DIR)

    logger.info("[5/6] Base de datos SQLite")
    conn = connect(DB_PATH)
    create_schema(conn)
    load_tables(conn, tables)

    logger.info("[6/6] Capa Gold")
    performance_df, target_perf_df, gold_results_df = build_gold(conn)
    validate_gold(performance_df, target_perf_df, gold_results_df)
    sheets_total = len(tables["scorecards"])
    if sheets_total:
        without_scores = sheets_total - int(tables["scorecards"]["has_scores"].astype(bool).sum())
        logger.info(f"{sheets_total} hojas en Silver = {sheets_total - without_scores} con puntuaciones (Gold) "
              f"+ {without_scores} sin puntuaciones (arqueros inscritos que no tiraron; "
              f"se conservan en Silver y no entran en Gold)")
    clubs_df = archer_club_history(conn)
    if len(clubs_df):
        changed = int((clubs_df.groupby('archer_id').size() > 1).sum())
        logger.info(f"Historial de clubes: {clubs_df['archer_id'].nunique()} arqueros, {changed} con más de un club")
    save_gold(performance_df, target_perf_df, gold_results_df, GOLD_DIR, clubs_df)

    if args.ml:
        logger.info("[ML] Puntuación esperada del arquero (aire libre)")
        from src.ml.score_forecast import run_experiment      # solo si se pide: necesita scikit-learn
        try:
            run_experiment(conn, GOLD_DIR / "ml_score_forecast.xlsx")
        except ValueError as error:
            logger.error(f"No se puede ejecutar: {error}")

        logger.info("[ML] Rango de la puntuación esperada: rondas completas y cobertura")
        from src.ml.range_check import run_range_check
        try:
            run_range_check(conn, GOLD_DIR / "ml_range_check.xlsx")
            from src.ml.ml_statistics import run_statistics
            logger.info("[ML] Validación estadística de los resultados")
            run_statistics(conn, GOLD_DIR / "ml_statistics.xlsx")
        except ValueError as error:
            logger.error(f"No se puede ejecutar: {error}")

    if args.archer or args.archer_id:
        archer_id = resolve_archer(args)
        if archer_id:
            print(f"\nFicha de {archer_id}")
            show_profile(conn, archer_id)

    conn.close()
    if excluded:
        logger.warning(f"Proceso completado con {len(excluded)} archivo(s) excluido(s) (ver arriba).")
    else:
        logger.info("Proceso completado.")


if __name__ == "__main__":
    main()
