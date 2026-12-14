"""Fragmentos de los libros y base vectorial (ChromaDB + embeddings de Gemini).

build_chunks detecta los libros de la carpeta (books.py), los divide en secciones y las trocea.
indexar guarda los fragmentos en ChromaDB por lotes, respetando la cuota gratuita de la API, y
escribe libros.json (nombre, número e idioma de cada libro) para que la app no tenga que leer los PDF.
El identificador de cada fragmento sale de su contenido (libro, capítulo, artículo y texto), no de su
posición: añadir, quitar o reordenar libros no estropea lo ya indexado, y volver a ejecutar solo indexa
los fragmentos que faltan. Una base creada con la versión anterior (chunk_0000...) se reconoce por el
texto de sus fragmentos, sin volver a pedir embeddings.
"""

import hashlib
import json
import logging
import re
import time
from collections import Counter
from pathlib import Path

from src.assistant.books import detectar_libros
from src.assistant.rulebook_parser import (completar_titulos_con_indice, primera_pagina_tras_indice,
                                           separar_en_articulos)

CHUNK_SIZE = 1000        # caracteres por fragmento (los artículos del reglamento son largos)
CHUNK_OVERLAP = 100      # solape entre fragmentos consecutivos de un mismo artículo
TAMANO_LOTE = 50
PAUSA_SEGUNDOS = 35
MAX_REINTENTOS = 3
NOMBRE_COLECCION = "reglamento_wa"
MODEL_EMBEDDING = "gemini-embedding-2"

logger = logging.getLogger(__name__)


def huella(texto, meta):
    """Identificador estable de un fragmento: depende del contenido, no del orden de los libros."""
    clave = "|".join(str(meta.get(k) or "") for k in ("libro", "capitulo", "articulo")) + "|" + texto
    return hashlib.sha1(clave.encode("utf-8")).hexdigest()[:20]


def describir_fuente(meta):
    """Cita de un fragmento: libro, capítulo y artículo (tal como aparece en el libro)."""
    if meta["articulo"]:
        titulo = f" ({meta['titulo']})" if meta["titulo"] else ""
        articulo = f"Artículo {meta['articulo']}{titulo}"
    else:
        articulo = "sin número de artículo"
    return f"{meta['libro']} · {meta['capitulo']} · {articulo}"


def build_chunks(carpeta_libros, overrides=None, verbose=True):
    """Devuelve (libros, fragmentos); cada fragmento es (texto, metadatos)."""
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    libros = detectar_libros(carpeta_libros, overrides, verbose)
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    fragmentos = []
    for libro in libros:
        if libro["idioma"] == "en":      # se salta el índice y se completan los títulos de capítulo con los del índice
            inicio = primera_pagina_tras_indice(libro["paginas"])
            secciones, _ = separar_en_articulos(libro["paginas_limpias"][inicio:], libro["config"])
            secciones = completar_titulos_con_indice(secciones, "\n".join(libro["paginas"]))
        else:
            secciones, _ = separar_en_articulos(libro["paginas_limpias"])
        for seccion in secciones:
            meta = {"libro": libro["nombre"], "idioma": libro["idioma"], "capitulo": seccion["capitulo"] or "",
                    "articulo": seccion["articulo"] or "", "titulo": seccion["titulo"] or ""}   # Chroma no admite None
            cabecera = describir_fuente(meta)
            for trozo in splitter.split_text(seccion["texto"]):
                fragmentos.append((f"[{cabecera}]\n{trozo}", meta))
    if verbose:
        logger.info(f"Fragmentos totales: {len(fragmentos)}")
    return libros, fragmentos


def indexar(libros, fragmentos, carpeta_chroma, api_key, purgar=False):
    """Indexa en ChromaDB lo que falte; se detiene con un aviso si se agota la cuota diaria."""
    from langchain_chroma import Chroma
    from langchain_core.documents import Document
    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    embeddings = GoogleGenerativeAIEmbeddings(model=MODEL_EMBEDDING, api_key=api_key)
    def crear():
        return Chroma(collection_name=NOMBRE_COLECCION, embedding_function=embeddings, persist_directory=str(carpeta_chroma))

    vectorstore = crear()
    documentos = [Document(page_content=t, metadata=m) for t, m in fragmentos]
    ids, vistos = [], {}
    for d in documentos:                                          # id por contenido; un texto repetido lleva sufijo
        h = huella(d.page_content, d.metadata)
        vistos[h] = vistos.get(h, 0) + 1
        ids.append(f"h_{h}" + (f"_{vistos[h]}" if vistos[h] > 1 else ""))
    guardado = vectorstore.get(include=["documents", "metadatas"])
    por_huella = {}                                              # huella -> ids guardados con ese contenido
    libro_de_id = {}
    for id_, texto, meta in zip(guardado["ids"], guardado["documents"], guardado["metadatas"]):
        por_huella.setdefault(huella(texto, meta or {}), []).append(id_)
        libro_de_id[id_] = (meta or {}).get("libro", "(sin libro)")
    actuales = {huella(d.page_content, d.metadata) for d in documentos}
    pendientes = [i for i, d in enumerate(documentos) if huella(d.page_content, d.metadata) not in por_huella]
    obsoletos = [i for h, ids_h in por_huella.items() if h not in actuales for i in ids_h]
    duplicados = [i for h, ids_h in por_huella.items() if h in actuales for i in ids_h[1:]]
    if obsoletos:
        por_libro = Counter(libro_de_id[i] for i in obsoletos)
        logger.warning("%d fragmentos de la base no corresponden a ningún PDF de la carpeta (libros quitados, "
                       "renombrados o de otra versión). Por libro: %s", len(obsoletos), dict(por_libro))
    if duplicados:
        logger.warning("%d fragmentos de la base están repetidos (mismo contenido con otro identificador)", len(duplicados))
    if purgar and (obsoletos or duplicados):
        for inicio in range(0, len(obsoletos + duplicados), 500):
            vectorstore.delete(ids=(obsoletos + duplicados)[inicio:inicio + 500])
        logger.info("Purga hecha: %d obsoletos y %d repetidos eliminados de la base", len(obsoletos), len(duplicados))
        obsoletos, duplicados = [], []
    elif obsoletos or duplicados:
        logger.info("Siguen en la base y el asistente puede usarlos; para quitarlos: "
                    "python tools/index_rulebooks.py --purgar")
    logger.info("Fragmentos pendientes: %d de %d (con la cuota gratuita de 1.000 al día: unos %d día(s))",
                len(pendientes), len(documentos), -(-len(pendientes) // 1000))

    agotada, espera_api = False, None
    for inicio in range(0, len(pendientes), TAMANO_LOTE):
        lote = pendientes[inicio:inicio + TAMANO_LOTE]
        for intento in range(1, MAX_REINTENTOS + 1):
            try:
                vectorstore.add_documents([documentos[i] for i in lote], ids=[ids[i] for i in lote])
                break
            except Exception as error:
                if "PerDay" in str(error):                      # límite diario: esperar un minuto no sirve
                    agotada = True
                    m = re.search(r"retry in (?:(\d+)h)?(?:(\d+)m)?(\d+)(?:\.\d+)?s", str(error))
                    espera_api = f"{int(m.group(1) or 0)} h {int(m.group(2) or 0)} min" if m else None
                    break
                if "RESOURCE_EXHAUSTED" not in str(error) or intento == MAX_REINTENTOS:
                    raise
                logger.warning(f"Límite por minuto alcanzado; espero 60 s y reintento ({intento}/{MAX_REINTENTOS})")
                time.sleep(60)
        if agotada:
            break
        logger.info(f"Indexados {inicio + len(lote)}/{len(pendientes)}")
        if inicio + TAMANO_LOTE < len(pendientes):
            time.sleep(PAUSA_SEGUNDOS)

    total = len(vectorstore.get()["ids"])
    Path(carpeta_chroma).mkdir(parents=True, exist_ok=True)
    (Path(carpeta_chroma) / "libros.json").write_text(json.dumps(
        [{k: libro[k] for k in ("archivo", "numero", "tipo", "nombre", "idioma")} for libro in libros],
        ensure_ascii=False, indent=1), encoding="utf-8")
    if agotada:
        aviso = f" La API indica que se puede reintentar dentro de {espera_api}." if espera_api else ""
        raise RuntimeError(f"Cuota diaria de embeddings agotada: hay {total} de {len(documentos)} fragmentos "
                           f"indexados.{aviso} Vuelve a ejecutar: solo se indexarán los que faltan.")
    logger.info("Base de datos: %d fragmentos; los %d de los PDF actuales están indexados "
                "(%d obsoletos y %d repetidos siguen en la base)", total, len(documentos), len(obsoletos), len(duplicados))
