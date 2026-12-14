# Probar la aplicación en el móvil

El móvil y el ordenador tienen que estar en la misma wifi. La dirección IP del ordenador se ve con `ipconfig` (Windows, línea «Dirección IPv4», por ejemplo `192.168.1.20`).

## Prototipo HTML

1. En el ordenador, desde la raíz del proyecto: `python -m http.server 8000 --directory docs/mockup/prototipo`
2. En el móvil, abrir `http://192.168.1.20:8000` (con la IP del ordenador).
3. Para tenerlo como icono: en Chrome (Android) menú ⋮ → «Añadir a la pantalla de inicio»; en Safari (iPhone) Compartir → «Añadir a pantalla de inicio». Se abre a pantalla completa como una app, aunque sigue siendo una página web: no funciona sin el ordenador encendido.

## Aplicación Streamlit

1. En el ordenador: `streamlit run app/streamlit_app.py --server.address 0.0.0.0`
2. En el móvil, abrir `http://192.168.1.20:8501`.
3. Si no carga, es casi siempre el cortafuegos de Windows: permitir Python en redes privadas cuando lo pregunte.

## Si no carga

- **«Ha tardado demasiado en responder» (`ERR_CONNECTION_TIMED_OUT`):** casi siempre el cortafuegos de Windows. La red debe estar marcada como privada (`Get-NetConnectionProfile`) y los puertos 8000 y 8501 abiertos para redes privadas. Al terminar se puede borrar la regla.
- **`ERR_SSL_PROTOCOL_ERROR` en el móvil y «Invalid HTTP request received» en la terminal:** el navegador del móvil está subiendo la dirección a `https://`, y el servidor solo habla `http://`. Chrome lo hace con «Usar siempre conexiones seguras»; se desactiva mientras se prueba o se usa otro navegador (en la prueba funcionó el navegador de Xiaomi).
- Escribir siempre la dirección completa con `http://` y la IP real del ordenador, no `localhost`.

## Qué mirar

- Que no haya desplazamiento horizontal, que los botones se puedan tocar y que el teclado numérico de «Registrar tirada» y la diana respondan al dedo.
- El prototipo guarda la demo en el navegador de cada dispositivo: lo hecho en el móvil no aparece en el ordenador.

## Límites

- Es una prueba en red local, no una publicación. Los datos reales no deben abrirse así fuera de casa.
- Una app instalable de verdad (con funcionamiento sin conexión) exigiría servirla por HTTPS; queda en `docs/trabajo_futuro.md`.
