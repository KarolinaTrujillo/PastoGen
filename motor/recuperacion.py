"""Modelo sintético de recuperación: B0 permanece fijo durante cada descanso."""

from math import exp, isfinite


def recuperar_forraje(b0: float, capacidad: float, tasa_base: float, dias: int) -> float:
    if not all(isfinite(x) for x in (b0, capacidad, tasa_base, dias)):
        raise ValueError('Los parámetros de recuperación deben ser finitos.')
    if capacidad <= 0 or not 0 <= b0 <= capacidad or tasa_base <= 0 or dias < 0:
        raise ValueError('Capacidad, remanente, tasa o días de descanso inválidos.')
    tasa_efectiva = tasa_base * b0 / capacidad
    return min(capacidad, max(b0, capacidad - (capacidad - b0) * exp(-tasa_efectiva * dias)))
