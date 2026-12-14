# Qué haría falta para poner la aplicación en funcionamiento

Complemento del TFM: qué necesita la aplicación para pasar de un uso local a un servicio y de qué dependería el coste. **No
se han consultado precios**: cualquier cifra debe comprobarse en el proveedor elegido antes de decidir.

## Hoy: uso local

| Pieza | Qué hace falta | Coste |
|---|---|---|
| Proceso de datos y modelo | Python 3.12 o superior y las dependencias de `requirements.txt` | Ninguno |
| Aplicación | `streamlit run` en el equipo de la administradora | Ninguno |
| Datos | Carpeta `data/` con los PDF descargados a mano | Ninguno |

Es suficiente para la presentación y para uso personal. La administración sin acceso en red es la opción más segura.

Para una demostración con datos ficticios y un enlace para el móvil, ver [Desplegar la aplicación](desplegar_streamlit.md).

## Para que la usen otras personas

| Necesidad | Opciones | De qué depende el coste |
|---|---|---|
| Servidor para la aplicación | Máquina propia, servidor virtual, plataforma de contenedores o un servicio de alojamiento de aplicaciones Streamlit | Memoria, tiempo encendido y número de usuarios |
| Base de datos | SQLite sirve para un usuario; con varios usuarios a la vez conviene una base gestionada (PostgreSQL) | Tamaño, copias de seguridad y disponibilidad |
| Acceso con usuarios | Proveedor de identidad externo (OIDC) o un marco con usuarios y permisos integrados (Django) | Número de usuarios y proveedor |
| Contenedor | `Dockerfile` (pendiente) y un registro de imágenes | Casi nulo si el registro es gratuito |
| Dominio y certificado HTTPS | Dominio propio y certificado | Anual |
| Asistente del reglamento | API de Gemini: embeddings (una sola vez, con la cuota gratuita en varios días) y una llamada por pregunta | Número de preguntas y tamaño de las respuestas |
| Copias de seguridad | Copia periódica de la base y de `models/` | Almacenamiento |

## Requisitos legales y de datos

- **Permiso de la Federación Cántabra.** Su Aviso Legal solo permite el uso personal; publicar resultados o enlazar su web
  exige autorización escrita.
- **Protección de datos (RGPD).** Los resultados con nombre son datos personales: hace falta una base legal (consentimiento de
  los arqueros), información clara sobre su uso, derecho de supresión (ya implementado) y medidas de seguridad. Conviene
  consultarlo con una persona experta antes de publicar.
- **Reglamento de World Archery.** Los libros no se redistribuyen: cada instalación los descarga y los indexa.

## Mantenimiento recurrente

| Tarea | Frecuencia | Esfuerzo |
|---|---|---|
| Descargar y cargar los PDF de cada competición | Tras cada competición | Minutos |
| Vigilar y, si procede, reentrenar y promover el modelo | Tras cada competición | Minutos |
| Revisar duplicados y alias de club | Tras cada carga | Minutos |
| Actualizar dependencias y revisar vulnerabilidades | Cada pocos meses (lo avisa la integración continua) | Horas |
| Renovar consentimientos caducados | Anual | Mínimo |

## Qué se haría primero

1. Pedir el permiso a la Federación.
2. Añadir el `Dockerfile` y probarlo.
3. Elegir proveedor de identidad y servidor, y presupuestar.
4. Hacer un piloto con un grupo pequeño de arqueros que hayan dado su consentimiento.
