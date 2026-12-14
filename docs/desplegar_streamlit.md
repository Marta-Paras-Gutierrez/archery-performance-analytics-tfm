# Desplegar la aplicación para abrirla desde el móvil

La aplicación de Streamlit se puede publicar con un enlace que se abre en el navegador del móvil. Esta guía usa **Streamlit Community Cloud**
y la **demostración con datos ficticios**. No se ha desplegado desde aquí: los pasos son los de la plataforma y conviene comprobarlos en
su documentación antes de empezar.

## Qué se publica y qué no

- Se publica la aplicación con `data_demo/` (PDF ficticios generados por `tools/make_demo_pdfs.py`). La base se crea sola al arrancar.
- **No se publican datos reales.** `data/` y `datos_reales.js` están fuera del repositorio y no deben subirse a ninguna plataforma. Con
  datos reales haría falta antes una evaluación del tratamiento (RGPD), un servidor con la base cifrada y copias de seguridad.
- **El escudo de la RFETA no está en el repositorio.** Quien genera el acta lo inserta como imagen (en Streamlit con «Escudo de la cabecera»; en el
  HTML con «Imagen del escudo», que solo queda en ese navegador). Sin imagen, el acta se imprime sin escudo.

## Pasos

1. El repositorio ya está en GitHub. Las dependencias de la aplicación están en `app/requirements.txt` (la plataforma lo busca junto al archivo principal).
2. Entrar en `share.streamlit.io` con la cuenta de GitHub y elegir **Create app**.
3. Repositorio `Marta-Paras-Gutierrez/archery-performance-analytics-tfm`, rama `main`, archivo principal `app/streamlit_app.py`.
4. En **Advanced settings**: versión de Python 3.12 o 3.13 y, en **Secrets**, esta línea:
   ```
   ARCHERY_DEMO = "1"
   ```
   Con ella la aplicación trabaja con `data_demo/`, crea la base si falta y crea cuentas de prueba (ver más abajo).
5. **Deploy**. Cuando termine, la plataforma da un enlace. Abrirlo en el móvil y, en el menú del navegador, «Añadir a la pantalla de inicio»
   para tener un icono como el de una aplicación.
6. En **Share** de la aplicación, comprobar si es pública o solo para personas invitadas, y elegir según quién deba verla.

## Cuentas de la demostración

Usuarios `arquera`, `entrenador`, `juez`, `admin` y `todo` (los cuatro perfiles), contraseña `demo-arco-2026`. Todos los datos son ficticios. La
pantalla de entrada los muestra. Si el enlace es público, cualquiera puede entrar: por eso no debe haber datos reales.

## Si no aparece la base de datos

La pantalla dice «No hay base de datos» cuando la demostración no ha podido crearla. Comprobar que el secreto `ARCHERY_DEMO = "1"` está guardado (Settings → Secrets) y reiniciar la aplicación; en la pantalla se muestra el error y en **Manage app → Logs** aparece completo.

## Límites

- **Los datos no se conservan.** El disco de la plataforma es temporal: al reiniciar o redesplegar se pierden las cuentas creadas a mano y las
  tiradas anotadas, y se vuelven a crear las cuentas de prueba. Para guardar de verdad hace falta una base externa (PostgreSQL gestionada).
- **Sin cobertura no funciona.** Streamlit necesita el servidor. Anotar sin conexión es el prototipo HTML o, mejor, una futura aplicación
  instalable (PWA; ver `trabajo_futuro.md`).
- **El prototipo HTML se publica aparte** como página estática (por ejemplo Netlify, Cloudflare Pages o GitHub Pages). `python tools/build_site_demo.py`
  prepara la carpeta `site_demo/` sin `datos_reales.js` y sin las pruebas; esa carpeta es la que se sube. Usa datos ficticios y
  guarda en el navegador de cada persona. Tiene todas las funciones del prototipo y se ve como el diseño original, pero no comparte datos entre dispositivos.
- **Aspecto en el móvil.** El menú lateral se pliega detrás del botón ≡ y las columnas se apilan en pantallas estrechas, pero el estilo se ha
  escrito sin ver la aplicación en un servidor real: hay que mirarla en el móvil y ajustar `STYLE` en `app/streamlit_app.py` si algo queda mal.

## Antes de hacer público el repositorio

El historial de Git conserva lo que se subió alguna vez, aunque después se borre (por ejemplo el escudo y el guion de la presentación). Por eso lo más seguro es
**crear un repositorio nuevo y público a partir de una copia limpia sin historial** y dejar el actual como privado. La copia se genera con un comando:

```
python tools/export_public.py ..\archery-performance-analytics-public --names nombres.txt
```

- Parte de los archivos que Git conoce y deja fuera `data/`, `models/`, `logs/`, `.devcontainer/`, los enunciados y referencias de la asignatura, `guion_presentacion.md`,
  `preguntas_defensa.md`, `datos_reales.js`, cualquier PDF, Word o Excel salvo los PDF ficticios de la demostración, y las claves.
- Borra las salidas guardadas de los notebooks.
- Revisa el resultado: PDF no permitidos, claves, correos y, con `--names`, los apellidos reales del archivo `nombres.txt` (una palabra por línea; vive solo en tu
  ordenador y no se sube). Si algo falla, termina con error y lo explica.

Después, en la carpeta nueva: `git init`, `git add .`, `git status` (mirar que no hay nada raro), commit y empujar a un repositorio nuevo de GitHub. A mano queda mirar las
capturas de `docs/mockup/` (no pueden mostrar nombres reales ni el escudo; se regeneraron sin él) y activar en GitHub la protección de la rama `main` si se quiere.

## Anotar sin cobertura (PWA)

La versión HTML publicada (`tools/build_site_demo.py`, carpeta `site_demo/` en Netlify, Cloudflare Pages o GitHub Pages) es una aplicación web instalable:

1. Abrir el enlace una vez **con cobertura** en el móvil (con Chrome o el navegador del móvil) y, en el menú, elegir «Instalar aplicación» o «Añadir a pantalla de inicio». Así se descargan todos los archivos al dispositivo.
2. En el campo, sin cobertura, abrir el icono: la aplicación carga igual y arriba aparece «Sin conexión». Las tiradas de «Registrar tirada» se guardan en el dispositivo y no caducan (a diferencia del resto de la demostración, que se reinicia a los 30 minutos).
3. Con cobertura, en «Mis tiradas» → «Exportar mis tiradas (JSON)». En la aplicación de Streamlit, «Mis tiradas» → «Importar tiradas del móvil» y subir ese archivo. Las repetidas se saltan.

Límites: solo funciona con `https` (o `localhost`); los datos están solo en ese navegador (si se borran los datos del sitio, se pierden las tiradas no exportadas); no hay sincronización automática, es una exportación e importación manual; formatos de campo y 3D no se importan porque Streamlit todavía no los tiene. Al cambiar cualquier archivo de la página hay que subir `VERSION` en `sw.js` para que los móviles descarguen la versión nueva.
