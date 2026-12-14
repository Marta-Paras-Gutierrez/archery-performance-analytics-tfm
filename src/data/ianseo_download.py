"""Descarga automática desde Ianseo (DESACTIVADA).

Los términos de uso de Ianseo prohíben la recogida automática o sistemática de datos sin
consentimiento escrito, así que de momento los PDF se descargan a mano a data/raw/.
Si se obtiene autorización, el flujo previsto sería:

1. Guardar el identificador de la competición (toId) en sources.xlsx.
2. Construir la URL del documento: https://ianseo.net/TourData/{año}/{toId}/{FICHERO}.pdf
3. Descargarlo a data/raw/ solo si todavía no existe (como download_rulebook en sources.py).
4. Pedir los ficheros con pausas y registrando fecha, URL y permiso en sources.xlsx.

El nombre del PDF de hojas de puntuación lo elige cada organizador, por lo que habría que
indicarlo o localizarlo a mano en cada competición.
"""
