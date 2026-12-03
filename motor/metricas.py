"""Referencias fijas, normalización y ranking; sin dependencias de la interfaz."""

from math import fsum, sqrt

from comun.modelos import Escenario, Metricas, Pesos
from comun.reglas import ajustar_forraje
from motor.recuperacion import recuperar_forraje

PESOS_PREDETERMINADOS: Pesos = {
    'aprovechamiento': 0.35, 'uniformidad': 0.25, 'cumplimiento': 0.40,
}
EPS = 1e-9


def limites_potrero(potrero: dict, planta: dict) -> tuple[float, float, float]:
    capacidad = potrero['superficie_ha'] * planta['capacidad_kg_ms_ha']
    return capacidad, capacidad * planta['fraccion_remanente_minimo'], capacidad * planta['fraccion_reingreso']


def referencias_aprovechables(escenario: Escenario) -> dict[str, float]:
    """Cosecha teórica al umbral; un día cosechado no tiene crecimiento."""
    plantas = {p['id']: p for p in escenario['plantas']}
    referencias = {}
    for potrero in escenario['potreros']:
        planta = plantas[potrero['planta_id']]
        capacidad, minimo, entrada = limites_potrero(potrero, planta)
        biomasa = b0 = ajustar_forraje(potrero['forraje_inicial_kg_ms'], minimo, capacidad)
        descanso = 0
        cosecha = 0.0
        for _ in range(escenario['duracion_dias']):
            if biomasa + EPS >= entrada:
                cosecha += max(0.0, biomasa - minimo)
                biomasa = b0 = minimo
                descanso = 0
            else:
                descanso += 1
                biomasa = recuperar_forraje(b0, capacidad, planta['tasa_recuperacion_dia'], descanso)
        referencias[potrero['id']] = cosecha
    return referencias


def medir_uniformidad(consumos: dict[str, float], referencias: dict[str, float]) -> tuple[float | None, float | None]:
    usos = [consumos[p] / referencia for p, referencia in referencias.items() if referencia > 0]
    if len(usos) < 2:
        return None, None
    media = fsum(usos) / len(usos)
    sigma = sqrt(fsum((u - media) ** 2 for u in usos) / len(usos))
    return sigma, 1.0 / (1.0 + sigma)


def calcular_metricas(consumos: dict[str, float], referencias: dict[str, float], demanda_total: float,
                      suma_cumplimientos: float, registros: int, complemento: float) -> Metricas:
    pasto = fsum(consumos.values())
    sigma, uniformidad = medir_uniformidad(consumos, referencias)
    return {
        'pasto_consumido_kg_ms': pasto,
        'desequilibrio_uso': sigma,
        'uniformidad': uniformidad,
        'cumplimiento_alimenticio': min(1.0, max(0.0, suma_cumplimientos / registros)),
        'aprovechamiento_normalizado': min(1.0, max(0.0, pasto / demanda_total)),
        'complemento_consumido_kg_ms': complemento,
    }


def calcular_aptitud(metricas: Metricas, pesos: Pesos) -> float:
    componentes = {
        'aprovechamiento': metricas['aprovechamiento_normalizado'],
        'uniformidad': metricas['uniformidad'],
        'cumplimiento': metricas['cumplimiento_alimenticio'],
    }
    peso_valido = sum(pesos[k] for k, v in componentes.items() if v is not None)
    return sum(pesos[k] * v for k, v in componentes.items() if v is not None) / peso_valido


def clave_evaluacion(incumplimientos: int, aptitud: float) -> tuple[bool, int, float]:
    """Mayor clave es mejor: factibilidad, menos infracciones y después aptitud."""
    return incumplimientos == 0, -incumplimientos, aptitud
