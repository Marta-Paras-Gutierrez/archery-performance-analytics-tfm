"""Lectura y troceado de los libros del reglamento de World Archery (asistente normativo).

El código procede del notebook del proyecto del asistente (proyecto_chat). Divide cada libro en
secciones (capítulo, artículo, título) a partir de su texto. Lo que cada libro necesita (idioma,
estructura) se detecta solo con books.py; aquí no hay ninguna lista de libros.
"""

import re
from collections import Counter

from pypdf import PdfReader

def leer_paginas(ruta):
    """Devuelve el texto de cada página de un PDF."""
    return [(pagina.extract_text() or "") for pagina in PdfReader(ruta).pages]

SOLO_NUMERO = re.compile(r"^\s*(?:AD-)?[\d.]+\s*$")   # línea que es solo un número de artículo (p. ej. "AD-2.1.1.")

def normalizar_linea(linea):
    """Sustituye los números por # para poder comparar 'Página 3 de 74' con 'Página 4 de 74'."""
    return re.sub(r"\d+", "#", linea.strip())

def quitar_cabeceras_y_pies(paginas, umbral=0.4):
    """Elimina las líneas con letras que se repiten en al menos el 40 % de las páginas.

    Las líneas que son solo un número de artículo no se consideran nunca cabeceras: en el Libro 7
    hay cientos de líneas «AD-2.1.1.», «AD-5.3.2.»... que, ignorando los números, parecen idénticas.
    """
    contador = Counter()
    for texto in paginas:
        contador.update({normalizar_linea(linea) for linea in texto.split("\n") if linea.strip() and not SOLO_NUMERO.match(linea)})
    repetidas = {linea for linea, veces in contador.items()
                 if veces / len(paginas) >= umbral and re.search(r"[A-Za-zÁÉÍÓÚáéíóú]", linea)}
    limpias = ["\n".join(linea for linea in texto.split("\n") if SOLO_NUMERO.match(linea) or normalizar_linea(linea) not in repetidas)
               for texto in paginas]
    return limpias, repetidas


RE_CAPITULO = re.compile(r"^\s*(?:CAP[IÍ]TULO|Cap[ií]tulo|CHAPTER|Chapter)\s+(\d+)\s*(?:[.:–-]\s*)?(.*)$")

RE_APENDICE = re.compile(r"^\s*(?:AP[ÉE]NDICE|Ap[ée]ndice|APPENDIX|Appendix)\s+(?:AD-)?(\d+)\s*(?:[.:–-]\s*)?(.*)$")

RE_PARTE = re.compile(r"^\s*PART\s+([IVX]+)\s*[.:]\s*(.*)$")

RE_ARTICULO = re.compile(r"^\s*((?:AD-)?\d{1,2}(?:\.\d{1,3}){1,5})\s*\.?\s*(.*)$")

RE_ARTICULO_AD = re.compile(r"^\s*(AD-\d{1,2})\s*\.\s*(.*)$")          # AD-2. ANTI-DOPING RULE VIOLATIONS

RE_REGLA = re.compile(r"^\s*(\d{1,3})\s*\.\s+(\S.*)$")                  # 5. Use of the IPC's 'Para' Mark

EMPIEZA_MAYUSCULA = re.compile(r"^[A-ZÁÉÍÓÚÑ‘“\"'(¿¡]")

FIN_TITULO_PARTIDO = ("al", "de", "del", "y", "en", "la", "el", "para", "–", "-",
                      "and", "of", "the", "for", "to", "in", "on")

def titulo_valido(texto, cfg):
    """Un título empieza por mayúscula (o por cifra en los libros en inglés, p. ej. '1440 Round')."""
    return bool(EMPIEZA_MAYUSCULA.match(texto)) or (bool(cfg.get("ingles")) and texto[:1].isdigit())

def _siguiente_no_vacia(lineas, i):
    j = i + 1
    while j < len(lineas) and not lineas[j].strip():
        j += 1
    return j

def separar_en_articulos(paginas_limpias, config=None):
    """Recorre el libro de principio a fin y lo divide en secciones.

    config (todas las claves son opcionales; sin ellas se comporta como con los libros en español):
      capitulo_inicial  texto que no pertenece a ningún capítulo (introducción) se guarda con este nombre
      capitulos_fijos   líneas exactas que abren un capítulo sin número (p. ej. "AD ANTI-DOPING CODE")
      reglas_un_nivel   el libro numera sus reglas con un solo nivel ("5. Título") de forma continua
      partes            el libro divide los capítulos en "PART I: ..."
      apendices_con_numeracion_propia  dentro de un apéndice se aceptan reglas "1. Título" y artículos "1.1"
    Devuelve las secciones y la lista de todos los apartados detectados (tengan o no texto propio).
    """
    cfg = config or {}
    capitulos_fijos = set(cfg.get("capitulos_fijos", []))
    lineas = "\n".join(paginas_limpias).split("\n")
    secciones, apartados = [], []

    capitulo_base = cfg.get("capitulo_inicial")   # texto del capítulo o apéndice actual (sin la parte)
    parte = ""
    capitulo = capitulo_base
    numero_capitulo = None   # número del capítulo actual (None en los apéndices)
    ultimo_capitulo = None   # último capítulo visto (para exigir que sean correlativos)
    en_apendice = False
    ultimo_apendice = 0
    ultima_regla = 0         # última regla de un solo nivel vista (libros con reglas "1.", "2."...)
    actual = {"capitulo": capitulo, "articulo": "", "titulo": "", "lineas": []}

    def cerrar_seccion():
        if actual["articulo"]:
            apartados.append(actual["articulo"])
        texto = "\n".join(actual["lineas"]).strip()
        if texto and actual["capitulo"] is not None:
            secciones.append({**actual, "texto": texto})

    def etiqueta():
        return f"{capitulo_base} · {parte}" if parte else capitulo_base

    i = 0
    while i < len(lineas):
        linea = lineas[i]
        if "...." in linea:                      # líneas del índice (con puntos guía): se ignoran
            i += 1
            continue

        # ---- capítulos sin número (por ejemplo "AD ANTI-DOPING CODE")
        if linea.strip() in capitulos_fijos:
            cerrar_seccion()
            capitulo_base, parte, numero_capitulo, en_apendice = linea.strip(), "", None, False
            capitulo = etiqueta()
            actual = {"capitulo": capitulo, "articulo": "", "titulo": "", "lineas": []}
            i += 1
            continue

        # ---- encabezado de capítulo o de apéndice
        m_cap, m_ape = RE_CAPITULO.match(linea), RE_APENDICE.match(linea)
        if m_cap and ultimo_capitulo is not None and int(m_cap.group(1)) != ultimo_capitulo + 1:
            m_cap = None                         # es una referencia a otro capítulo dentro del texto
        if m_ape and not (ultimo_apendice < int(m_ape.group(1)) <= ultimo_apendice + (2 if cfg else 1)):
            m_ape = None                         # los apéndices son correlativos (en inglés se admite un hueco)
        m = m_cap or m_ape
        if m and m.group(2).strip() and not EMPIEZA_MAYUSCULA.match(m.group(2).strip()):
            m = m_cap = m_ape = None
        if m:
            titulo = m.group(2).strip()
            if not titulo:                       # el título está en la línea siguiente
                j = _siguiente_no_vacia(lineas, i)
                titulo = lineas[j].strip() if j < len(lineas) else ""
                i = j
            while titulo and (titulo.split()[-1].lower() in FIN_TITULO_PARTIDO or titulo.endswith(",")):   # título en dos líneas
                j = _siguiente_no_vacia(lineas, i)
                if j >= len(lineas):
                    break
                titulo = f"{titulo} {lineas[j].strip()}"
                i = j
            if cfg.get("ingles") and titulo.isupper():   # p. ej. "VISUALLY IMPAIRED – SPORT CLASSES" / "AND SPOTTERS"
                j = _siguiente_no_vacia(lineas, i)
                while (j < len(lineas) and lineas[j].strip().isupper() and len(lineas[j].strip()) <= 60
                       and not lineas[j].strip()[0].isdigit() and not RE_CAPITULO.match(lineas[j])
                       and not RE_APENDICE.match(lineas[j]) and not RE_PARTE.match(lineas[j])
                       and "...." not in lineas[j]):
                    titulo = f"{titulo} {lineas[j].strip()}"
                    i = j
                    j = _siguiente_no_vacia(lineas, i)
            cerrar_seccion()
            parte = ""
            if m_cap:
                numero_capitulo = ultimo_capitulo = int(m.group(1))
                en_apendice = False
                capitulo_base = f"Capítulo {numero_capitulo}. {titulo}" if not cfg.get("ingles") else f"Chapter {numero_capitulo}. {titulo}"
            else:
                ultimo_apendice, numero_capitulo, en_apendice = int(m.group(1)), None, True
                ultima_regla = 0
                nombre = "Appendix" if cfg.get("ingles") else "Apéndice"
                capitulo_base = f"{nombre} {ultimo_apendice}. {titulo}" if titulo else f"{nombre} {ultimo_apendice}"
            capitulo = etiqueta()
            actual = {"capitulo": capitulo, "articulo": "", "titulo": "", "lineas": []}
            i += 1
            continue

        # ---- parte dentro de un capítulo ("PART IV: THE CLASSIFICATION PROCESS")
        if cfg.get("partes"):
            m_parte = RE_PARTE.match(linea)
            if m_parte and capitulo_base:
                titulo = m_parte.group(2).strip()
                while titulo and (titulo.split()[-1].lower() in FIN_TITULO_PARTIDO or titulo.endswith(",")):
                    j = _siguiente_no_vacia(lineas, i)
                    if j >= len(lineas):
                        break
                    titulo = f"{titulo} {lineas[j].strip()}"
                    i = j
                cerrar_seccion()
                parte = f"Part {m_parte.group(1)}: {titulo}"
                capitulo = etiqueta()
                actual = {"capitulo": capitulo, "articulo": "", "titulo": "", "lineas": []}
                i += 1
                continue

        # ---- regla de un solo nivel ("5. Use of the IPC's 'Para' Mark") y artículos "AD-2. TÍTULO"
        secuencial = cfg.get("reglas_un_nivel") or (en_apendice and cfg.get("apendices_con_numeracion_propia"))
        if capitulo is not None:
            m_ad = RE_ARTICULO_AD.match(linea) if cfg.get("antidopaje") else None
            if m_ad and (m_ad.group(2) == "" or EMPIEZA_MAYUSCULA.match(m_ad.group(2))):
                cerrar_seccion()
                resto = m_ad.group(2).strip()
                actual = {"capitulo": capitulo, "articulo": m_ad.group(1), "titulo": resto if len(resto) <= 90 else "",
                          "lineas": [] if len(resto) <= 90 else [resto]}
                i += 1
                continue
            m_reg = RE_REGLA.match(linea) if secuencial else None
            if m_reg and ultima_regla < int(m_reg.group(1)) <= ultima_regla + 2 and len(m_reg.group(2)) <= 90 \
                    and EMPIEZA_MAYUSCULA.match(m_reg.group(2)):
                cerrar_seccion()
                ultima_regla = int(m_reg.group(1))
                actual = {"capitulo": capitulo, "articulo": m_reg.group(1), "titulo": m_reg.group(2).strip(), "lineas": []}
                i += 1
                continue

        # ---- encabezado de artículo (por ejemplo "12.1.4.1. 'Sets' individuales")
        m_art = RE_ARTICULO.match(linea)
        if m_art and capitulo is not None:
            numero, resto = m_art.group(1), m_art.group(2).strip()
            primero = int(re.sub(r"^AD-", "", numero).split(".")[0])
            if cfg.get("antidopaje") and numero.startswith("AD-"):
                encaja = True
            elif cfg.get("reglas_un_nivel"):
                encaja = primero == ultima_regla
            elif secuencial:
                encaja = True
            else:
                # Se acepta si encaja con el capítulo actual (o con la numeración propia del capítulo 3 del
                # Libro 2, que usa 1.x y 3.x) o, como excepción, si tiene 3 niveles y un título corto,
                # porque el reglamento arrastra algunos números de capítulos antiguos (p. ej. 2.5.1 en el 12).
                encaja = (en_apendice or primero == numero_capitulo or (numero_capitulo == 3 and primero in (1, 3))
                          or (numero.count(".") >= 2 and 0 < len(resto) <= 90))
            if encaja and (resto == "" or titulo_valido(resto, cfg)):
                cerrar_seccion()
                titulo = resto if len(resto) <= 90 else ""
                actual = {"capitulo": capitulo, "articulo": numero, "titulo": titulo,
                          "lineas": [] if titulo or not resto else [resto]}
                i += 1
                continue

        if capitulo is not None:                 # texto normal: pertenece a la sección actual
            actual["lineas"].append(linea)
        i += 1

    cerrar_seccion()
    return secciones, apartados

def primera_pagina_tras_indice(paginas):
    """Índice de la primera página posterior al índice (páginas con muchas líneas con puntos guía)."""
    ultima = -1
    for i, texto in enumerate(paginas[:20]):
        if sum(1 for linea in texto.split("\n") if "...." in linea) >= 5:
            ultima = i
    return ultima + 1

RE_TITULO_INDICE = re.compile(r"^\s*(CHAPTER|Chapter|APPENDIX|Appendix)\s+(?:AD-)?(\d+)\s*(?:[.:–-]\s*)?(.+?)\s*\.{3,}", re.M)

def completar_titulos_con_indice(secciones, texto_original):
    """Sustituye el título de capítulo/apéndice por el del índice cuando el del texto está cortado."""
    del_indice = {}
    for tipo, numero, titulo in RE_TITULO_INDICE.findall(texto_original):
        clave = ("Chapter" if tipo.lower() == "chapter" else "Appendix", int(numero))
        del_indice.setdefault(clave, re.sub(r"\s+", " ", titulo).strip())
    for sec in secciones:
        base, _, parte = sec["capitulo"].partition(" · ")
        m = re.match(r"^(Chapter|Appendix) (\d+)\. (.*)$", base)
        if not m:
            continue
        completo = del_indice.get((m.group(1), int(m.group(2))))
        if completo and len(completo) > len(m.group(3)) and completo.casefold().startswith(m.group(3).casefold()):
            sec["capitulo"] = f"{m.group(1)} {m.group(2)}. {completo}" + (f" · {parte}" if parte else "")
    return secciones


# Entradas del índice: líneas con puntos guía que empiezan por un número de artículo
RE_ENTRADA_INDICE_ES = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,3})+)\.?\s+.+?\.{3,}\s*\d+\s*$", re.M)

RE_ENTRADA_INDICE_EN = re.compile(r"^\s*((?:AD-)?\d{1,2}(?:\.\d{1,3})*)\.?\s+.+?\.{3,}\s*\S*\s*$", re.M)
