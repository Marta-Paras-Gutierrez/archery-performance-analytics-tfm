"""Evaluación de la recuperación del asistente: ¿el fragmento correcto está entre los primeros que se encuentran?

Cada pregunta de prueba lleva el libro y el artículo donde está la respuesta (los escribe una persona que conoce el
reglamento; aquí no se inventan). La métrica es el acierto@k (el artículo esperado aparece entre los k primeros fragmentos)
y el rango recíproco medio (MRR). No llama a ningún modelo de lenguaje: solo mide la búsqueda, que es lo que decide si
la respuesta puede citar el artículo correcto.
"""

import logging
import re

import pandas as pd

logger = logging.getLogger(__name__)

COLUMNS = ["pregunta", "libro", "articulo", "idioma"]      # idioma opcional (es/en)


def normalize_article(value):
    """'Artículo 7.3.1.' y '7.3.1' son el mismo artículo."""
    return re.sub(r"[^0-9A-Za-z.]", "", str(value or "").lower().replace("artículo", "").replace("article", "")).strip(".")


def is_hit(meta, libro, articulo):
    """El fragmento es del artículo esperado (o de un apartado de ese artículo: 7.3 acierta con 7.3.1) y del libro esperado."""
    got, want = normalize_article(meta.get("articulo")), normalize_article(articulo)
    same_article = bool(want) and (got == want or got.startswith(want + "."))
    same_book = (not libro) or str(libro).lower() in str(meta.get("libro", "")).lower()
    return same_article and same_book


def evaluate(retriever, questions, k=6):
    """retriever(pregunta, k) -> lista de metadatos (uno por fragmento, en orden de relevancia)."""
    rows = []
    for q in questions.to_dict("records"):
        metas = retriever(q["pregunta"], k)
        rank = next((i for i, m in enumerate(metas, start=1) if is_hit(m, q.get("libro"), q.get("articulo"))), None)
        rows.append({**q, "rango": rank, "acierto": rank is not None})
    results = pd.DataFrame(rows, columns=COLUMNS + ["rango", "acierto"])      # con las columnas aunque no haya preguntas
    results["acierto"] = results["acierto"].astype(bool)                      # vacía sería de tipo objeto y no filtraría
    return results


def summary(results, ks=(1, 3, 6)):
    """Acierto@k y MRR sobre todas las preguntas."""
    n = len(results)
    out = {"preguntas": n}
    for k in ks:
        out[f"acierto@{k}"] = round(float((results["rango"].notna() & (results["rango"] <= k)).sum()) / n, 3) if n else None
    out["MRR"] = round(float((1 / results["rango"]).fillna(0).mean()), 3) if n else None
    return out


def load_questions(path):
    """Lee las preguntas de prueba (Excel con las columnas pregunta, libro, articulo y, si se quiere, idioma)."""
    table = pd.read_excel(path, dtype=str).fillna("")
    missing = [c for c in COLUMNS[:3] if c not in table.columns]
    if missing:
        raise ValueError(f"Faltan columnas en {path}: {missing}")
    table = table[table["pregunta"].str.strip() != ""]
    if "idioma" not in table.columns:
        table["idioma"] = ""
    return table[COLUMNS].reset_index(drop=True)


def chroma_retriever(carpeta_chroma, api_key):
    """Recuperador real sobre la base indexada (necesita la clave de Gemini para calcular el embedding de cada pregunta)."""
    from langchain_chroma import Chroma
    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    from src.assistant.indexing import MODEL_EMBEDDING, NOMBRE_COLECCION

    store = Chroma(collection_name=NOMBRE_COLECCION, embedding_function=GoogleGenerativeAIEmbeddings(model=MODEL_EMBEDDING, api_key=api_key),
                   persist_directory=str(carpeta_chroma))
    return lambda pregunta, k: [d.metadata for d in store.similarity_search(pregunta, k=k)]
