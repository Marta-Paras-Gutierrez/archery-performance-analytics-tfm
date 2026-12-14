"""Detección automática de cada libro del reglamento: nombre, idioma y estructura.

Antes había que escribir a mano, para cada libro, su título, su idioma y sus opciones de lectura
(diccionario LIBROS del notebook). Ahora basta con dejar el PDF en la carpeta de libros:

- nombre: de la portada ("Book 2 / Events" o "Libro 2 / Pruebas y Torneos"); si no trae número,
  del nombre del archivo (libro_5_1_... = 5.1).
- idioma: el que más palabras comunes tiene (español o inglés) en las primeras páginas.
- estructura (partes, reglas de un solo nivel, capítulos sin número): se deduce del texto.

Comprobado con los libros 1, 2, 3, 4 y 5.1: detecta las mismas secciones que la configuración manual.
Los libros 5, 6 y 7 no se han podido probar; por eso detect_books imprime lo que detecta y
acepta `overrides` ({archivo: {...}}) para corregir un caso concreto sin tocar el código.
"""

import logging
import re
from pathlib import Path

from src.assistant.rulebook_parser import (RE_PARTE, leer_paginas, primera_pagina_tras_indice,
                                           quitar_cabeceras_y_pies)

logger = logging.getLogger(__name__)

# Orden de indexación: los identificadores de los fragmentos dependen del orden, así que los libros
# conocidos mantienen el de la versión anterior y los nuevos se añaden siempre al final.
ORDEN_CONOCIDO = ["2", "3", "4", "1", "5", "6", "5.1", "7"]
PALABRAS_ES = {"de", "la", "el", "los", "las", "que", "en", "y", "del", "para", "por", "con", "una", "se", "un"}
PALABRAS_EN = {"the", "of", "and", "to", "in", "for", "is", "be", "shall", "that", "with", "by", "on", "an"}
RUIDO_PORTADA = re.compile(r"^(effective|vigente|efectivo|version|versión)\b", re.I)
RE_NUMERO_PORTADA = re.compile(r"^(?:Libro|Book)\s+(\d+(?:\.\d+)?)$", re.I)
RE_NUMERO_ARCHIVO = re.compile(r"(?:libro|book)[_\- ]?(\d+)(?:[_.](\d+))?", re.I)
RE_CAPITULO_FIJO = re.compile(r"^AD [A-Z -]+CODE$")


def detectar_idioma(texto):
    """'es' o 'en' según las palabras comunes más frecuentes del texto."""
    palabras = re.findall(r"[a-záéíóúñ]+", texto.lower())
    es, en = sum(p in PALABRAS_ES for p in palabras), sum(p in PALABRAS_EN for p in palabras)
    return "es" if es > en else "en"


def _portada(paginas):
    return [linea.strip() for linea in paginas[0].splitlines() if linea.strip()]


def _titulo(lineas):
    """Líneas del título (sin fechas ni versión ni 'Libro N'); '-Eventos-' pasa a '(Eventos)'."""
    principales, entre_guiones = [], []
    for linea in lineas:
        if RUIDO_PORTADA.match(linea) or RE_NUMERO_PORTADA.match(linea):
            continue
        if linea.startswith("-") and linea.endswith("-") and len(linea) > 2:
            entre_guiones.append(linea.strip("- "))
        else:
            principales.append(linea)
    titulo = ": ".join(principales)
    return f"{titulo} ({', '.join(entre_guiones)})" if entre_guiones else titulo


def _nombre_de_archivo(stem):
    """'2201 - Eventos RFETA - 2026-11-11' -> '2201 - Eventos RFETA'."""
    sin_fecha = re.sub(r"\s*[-_]\s*\d{4}-\d{2}-\d{2}.*$", "", stem.replace("_", " "))
    return re.sub(r"\s*[-_]\s*[A-Z]{2}\d{2}$", "", sin_fecha).strip() or stem


def _numero(lineas, archivo):
    for linea in lineas:
        m = RE_NUMERO_PORTADA.match(linea)
        if m:
            return m.group(1)
    m = RE_NUMERO_ARCHIVO.search(archivo)
    if m:
        return m.group(1) + (f".{m.group(2)}" if m.group(2) else "")
    return None


def _estructura(paginas_limpias, inicio):
    """Opciones de lectura de un libro en inglés, deducidas del texto del cuerpo (sin el índice)."""
    lineas = [linea for linea in "\n".join(paginas_limpias[inicio:]).split("\n") if "...." not in linea]
    partes = {m.group(1) for m in map(RE_PARTE.match, lineas) if m}
    fijos = sorted({linea.strip() for linea in lineas if RE_CAPITULO_FIJO.match(linea.strip())})
    config = {"ingles": True, "capitulo_inicial": "Introduction"}
    if len(partes) >= 2:
        # Libros divididos en "PART I: ..." (el único de este tipo es el 5.1): reglas numeradas de un solo nivel
        config.update({"reglas_un_nivel": True, "partes": True})
    else:
        config["apendices_con_numeracion_propia"] = True
    if fijos:
        config["capitulos_fijos"] = fijos
        config["antidopaje"] = True
    return config


def detectar_libro(ruta, overrides=None):
    """Datos del libro: archivo, número, nombre, idioma, config y las páginas leídas."""
    ruta = Path(ruta)
    paginas = leer_paginas(ruta)
    lineas = _portada(paginas)
    idioma = detectar_idioma(" ".join(paginas[1:12]) or paginas[0])
    numero = _numero(lineas, ruta.name)
    if numero:
        nombre = f"Libro {numero} – {_titulo(lineas)}" + (" (en inglés)" if idioma == "en" else "")
    else:       # documento que no es un libro de World Archery (normativa RFETA...): el nombre del archivo, sin fecha ni código
        nombre = _nombre_de_archivo(ruta.stem)
    limpias, _ = quitar_cabeceras_y_pies(paginas)
    config = _estructura(limpias, primera_pagina_tras_indice(paginas)) if idioma == "en" else {}
    config.update((overrides or {}).get(ruta.name, {}))
    return {"archivo": ruta.name, "numero": numero, "tipo": "libro" if numero else "documento",
            "nombre": nombre, "idioma": idioma,
            "config": config, "paginas": paginas, "paginas_limpias": limpias}


def _orden(libro):
    n = libro["numero"]
    return (ORDEN_CONOCIDO.index(n) if n in ORDEN_CONOCIDO else len(ORDEN_CONOCIDO), n or "", libro["archivo"])


def detectar_libros(carpeta, overrides=None, verbose=True):
    """Detecta todos los PDF de la carpeta, en el orden de indexación."""
    libros, ilegibles = [], []
    for ruta in sorted(Path(carpeta).glob("*.pdf")):
        try:
            libros.append(detectar_libro(ruta, overrides))
        except Exception as error:                      # PDF vacío (0 bytes), dañado o protegido
            ilegibles.append(f"{ruta.name} ({type(error).__name__})")
    if ilegibles:
        # No se sigue con menos libros: cambiarían los identificadores de los fragmentos ya indexados
        raise ValueError("No se pueden leer estos PDF de " + str(carpeta) + ": " + ", ".join(ilegibles)
                         + ". Vuelve a copiarlos (un archivo de 0 bytes es una copia a medias) o bórralos de la carpeta.")
    libros.sort(key=_orden)
    if verbose:
        for libro in libros:
            logger.info(f"{libro['archivo']}: «{libro['nombre']}» · idioma {libro['idioma']} · {len(libro['paginas'])} páginas · {libro['config'] or 'sin opciones'}")
    return libros


def descripcion_libros(libros):
    """Frase para el system prompt con los libros y documentos disponibles y su idioma."""
    solo_libros = [libro for libro in libros if libro.get("tipo", "libro") == "libro"]
    otros = [libro for libro in libros if libro.get("tipo", "libro") != "libro"]
    texto = "Los libros disponibles son: " + "; ".join(libro["nombre"].replace(" (en inglés)", "") for libro in solo_libros) + "."
    if otros:
        texto += " También están disponibles estos documentos de normativa: " + "; ".join(libro["nombre"] for libro in otros) + "."
    es = [libro["numero"] for libro in solo_libros if libro["idioma"] == "es"]
    en = [libro["numero"] for libro in solo_libros if libro["idioma"] == "en"]
    texto += f" Los libros {', '.join(es)} están en español; los libros {', '.join(en)} están en inglés."
    if otros:
        texto += " Los documentos de normativa están en español."
    return texto
