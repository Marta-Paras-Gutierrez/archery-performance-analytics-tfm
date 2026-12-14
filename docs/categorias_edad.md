# Categorías de edad

Tabla dada por la autora del trabajo (edad máxima de cada categoría):

| Categoría | Hasta |
|---|---|
| Pre-benjamín | 8 años |
| Benjamín | 10 años |
| Alevín | 12 años |
| Infantil | 14 años |
| Cadete | 18 años |
| Junior | 21 años |
| Senior | 50 años |
| Veterano | más de 50 años |

## Cómo se usa en la aplicación

- Es **menor** quien tiene una clase de menores: Pre-benjamín, Benjamín, Alevín, Infantil y Cadete. También se tratan como menores las etiquetas de la Federación Sub 15, Alevín U15 y Sub 18 (`MINOR_CLASSES` en `src/services/ficha_view.py` y `real.js` del prototipo).
- Junior (hasta 21), Senior y Veterano no son menores.
- **Suposición:** «Cadete hasta 18 años» se trata siempre como menor. Quien cumple 18 durante la temporada seguiría contando como menor hasta que cambie de clase. Es la opción más prudente para pedir la aceptación del tutor.
- La clase de edad de una persona se toma de su resultado más reciente; los menores suben de clase y no bajan. En campo la edad no figura en las hojas y se avisa de que no está confirmada.
