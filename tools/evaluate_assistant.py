"""Evalúa la búsqueda del asistente del reglamento con preguntas de prueba (acierto@k y MRR).

Uso (desde la raíz):  python tools/evaluate_assistant.py [--k 6]
Necesita la base indexada (data/chroma_rulebooks/), la clave GEMINI_API_KEY en .env y el Excel
data/reference/assistant_eval.xlsx con las columnas: pregunta, libro, articulo (y opcionalmente idioma).
Si el Excel no existe, crea uno vacío con esas columnas para que se rellene con preguntas reales.
"""

import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd   # noqa: E402

from src.assistant import evaluation   # noqa: E402
from src.log import setup_logging      # noqa: E402

logger = logging.getLogger(__name__)
QUESTIONS = ROOT / "data" / "reference" / "assistant_eval.xlsx"
CHROMA = ROOT / "data" / "chroma_rulebooks"
RESULTS = ROOT / "data" / "gold" / "assistant_eval_results.xlsx"


def main():
    setup_logging(verbose=False)
    k = int(sys.argv[sys.argv.index("--k") + 1]) if "--k" in sys.argv else 6
    if not QUESTIONS.exists():
        QUESTIONS.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(columns=evaluation.COLUMNS).to_excel(QUESTIONS, index=False)
        logger.info(f"Creado {QUESTIONS.name} vacío: rellénalo con preguntas reales (pregunta, libro, articulo) y vuelve a ejecutar")
        return 0
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        logger.warning("python-dotenv no está instalado: la clave debe estar ya en el entorno")
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or not CHROMA.exists():
        logger.error("Falta GEMINI_API_KEY en .env o la base indexada (python tools/index_rulebooks.py)")
        return 1
    questions = evaluation.load_questions(QUESTIONS)
    if questions.empty:
        logger.error("No hay preguntas en el Excel")
        return 1
    results = evaluation.evaluate(evaluation.chroma_retriever(CHROMA, api_key), questions, k=k)
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    results.to_excel(RESULTS, index=False)
    logger.info(f"Resultado: {evaluation.summary(results, ks=(1, 3, k))}")
    logger.info(f"Detalle en {RESULTS.name}; revisa las preguntas con acierto=False")
    return 0


if __name__ == "__main__":
    sys.exit(main())
