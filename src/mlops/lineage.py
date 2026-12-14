"""Linaje de los datos: firma del DataFrame y hash de su contenido.

La firma (campo: tipo) y el hash se calculan al entrenar y se guardan con el modelo: así se sabe con
qué datos se entrenó y se puede comprobar después que los datos no han cambiado.
"""

import hashlib


def dataframe_signature(df):
    """Firma: nombre de cada campo y su tipo, en orden."""
    return {column: str(dtype) for column, dtype in df.dtypes.items()}


def dataframe_hash(df):
    """SHA-256 del contenido: no depende del orden de las filas ni del índice."""
    ordered = df[sorted(df.columns)].sort_values(sorted(df.columns)).reset_index(drop=True)
    payload = ordered.to_csv(index=False, float_format="%.10g").encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def snapshot(df, name):
    """Resumen verificable de un conjunto de datos: nombre, filas, firma y hash."""
    return {"name": name, "rows": int(len(df)), "signature": dataframe_signature(df), "sha256": dataframe_hash(df)}


def file_hash(path):
    """SHA-256 de un archivo (para el catálogo de PDF y bases de datos)."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()
