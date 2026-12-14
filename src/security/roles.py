"""Perfiles de la aplicación (diseño previsto; todavía sin implementar).

Solo el perfil de arquero está en marcha. Resto de perfiles, qué verían y qué falta:

- Arquero: su ficha (archer_id propio), ranking, registros y tendencia de flechas.
  Falta: inicio de sesión (usuario y contraseña con hash) que lo vincule a su archer_id.
- Entrenador: ranking general y, solo si el arquero lo autoriza, su evolución y tendencia.
  Falta: el arquero genera un código de invitación con caducidad que puede revocar;
  el entrenador lo canjea y se guarda la relación (coach_id, archer_id, vigente).
- Juez: libros de World Archery con versión y fecha, tablas de edad por distancia y
  documentos de cada federación, con un asistente de preguntas breves que responde solo con
  esas fuentes (ver docs/hoja_de_ruta.md). Falta: tabla de documentos con fuente, versión
  y fecha de consulta; apelaciones solo de fuentes oficiales y sin datos personales.
- Organizador / club (posible): subir resultados de sus competiciones. Falta: permisos
  de escritura limitados a sus propias competiciones y detección de competiciones repetidas.

Consentimiento para ver la ficha de otra persona (previsto):
- Buscar o abrir la ficha de alguien requiere sesión iniciada Y un permiso concedido por
  ese arquero desde su cuenta (tabla consents: archer_id, grantee_id, alcance, creado,
  caduca, revocado).
- Es una doble comprobación automática: si el permiso está vigente y la sesión es válida,
  se accede sin más pasos; si el arquero cambia de móvil, solo tiene que volver a entrar
  en su cuenta; si retira el permiso, el acceso se cierra de inmediato.
- Sin permiso no se muestra nada de la persona (ni siquiera si existe).

Regla común: cada perfil consulta solo lo que necesita y nunca ve nombres reales.
"""
