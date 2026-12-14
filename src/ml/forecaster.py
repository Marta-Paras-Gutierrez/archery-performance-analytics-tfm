"""Modelo de producción: puntuación esperada = media de las tiradas anteriores del arquero en su división.

Es el método que ganó en la validación (entrega 3). El modelo guarda solo parámetros (el rango por ronda
y las medias de cada división), nunca datos de personas: el historial del arquero se pasa al predecir.

Rangos de funcionamiento (los comprueba validate; ver docs/modelo_y_reentrenamiento.md):
- división: R, C, B, L, T o AS;  rondas previstas: 1 o 2 (las que hay en los datos de entrenamiento);
- sin resultados previos del arquero se devuelve la media de su división, marcada como poco fiable;
- con 1 o 2 resultados previos el rango se marca como poco fiable.
"""

from dataclasses import asdict, dataclass

import pandas as pd

from src.config import MAX_ROUND_SCORE
from src.ml.range_check import expected_total

KNOWN_DIVISIONS = ("R", "C", "B", "L", "T", "AS")
ALLOWED_ROUNDS = (1, 2)
LOW_HISTORY = 2


class ForecastInputError(ValueError):
    """Entrada fuera de los rangos de funcionamiento: se rechaza con un mensaje claro."""


@dataclass(frozen=True)
class ForecastRequest:
    archer_id: str
    division_code: str
    rounds_planned: int = 2

    def validate(self):
        if not isinstance(self.archer_id, str) or not self.archer_id.strip():
            raise ForecastInputError("archer_id debe ser un texto no vacío")
        if self.division_code not in KNOWN_DIVISIONS:
            raise ForecastInputError(f"division_code «{self.division_code}» no válido; usar uno de {KNOWN_DIVISIONS}")
        if isinstance(self.rounds_planned, bool) or self.rounds_planned not in ALLOWED_ROUNDS:
            raise ForecastInputError(f"rounds_planned debe ser uno de {ALLOWED_ROUNDS}, no {self.rounds_planned!r}")
        return self


@dataclass(frozen=True)
class ForecastResult:
    archer_id: str
    division_code: str
    rounds_planned: int
    per_round: float
    expected_total: int
    range_low: int
    range_high: int
    previous_results: int
    reliable: bool
    cold_start: bool
    model_version: str = ""

    def to_dict(self):
        return asdict(self)


# Firma del modelo: esquema de entrada y de salida
SIGNATURE = {
    "input": {"archer_id": "str", "division_code": "str (R, C, B, L, T, AS)", "rounds_planned": "int (1 o 2)",
              "history": "DataFrame con score_round: float64 (puntuación por ronda de sus tiradas anteriores en la división)"},
    "output": {"per_round": "float", "expected_total": "int", "range_low": "int", "range_high": "int",
               "previous_results": "int", "reliable": "bool", "cold_start": "bool", "model_version": "str"},
}


class MeanScoreForecaster:
    kind = "mean_of_previous"

    def __init__(self, interval_per_round, division_means):
        self.interval_per_round = float(interval_per_round)
        self.division_means = {k: float(v) for k, v in division_means.items()}

    def predict(self, request, history, model_version=""):
        """history: resultados anteriores del arquero en esa división (columna score_round)."""
        request.validate()
        scores = pd.to_numeric(history["score_round"], errors="coerce").dropna() if len(history) else pd.Series(dtype=float)
        if (scores > MAX_ROUND_SCORE["outdoor"]).any() or (scores < 0).any():
            raise ForecastInputError("el historial tiene puntuaciones fuera del rango posible (0 a "
                                     f"{MAX_ROUND_SCORE['outdoor']} por ronda)")
        cold = scores.empty
        per_round = float(scores.mean()) if not cold else self.division_means.get(request.division_code)
        if per_round is None:
            raise ForecastInputError(f"no hay media de referencia para la división {request.division_code}")
        total = expected_total(per_round, request.rounds_planned, self.interval_per_round)
        return ForecastResult(request.archer_id, request.division_code, request.rounds_planned, round(per_round, 1),
                              total["esperada"], total["rango_bajo"], total["rango_alto"], int(len(scores)),
                              len(scores) > LOW_HISTORY, cold, model_version)
