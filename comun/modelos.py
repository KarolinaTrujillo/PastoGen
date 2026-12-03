"""Contrato de datos JSON entre interfaz y motor. Cantidades en kg de MS.

Las fechas de salida son inclusivas. Los días internos comienzan en cero.
TypedDict describe el contrato; validar_escenario realiza su validación real.
"""

from typing import NotRequired, TypedDict


class Planta(TypedDict):
    id: str
    nombre: str
    tasa_recuperacion_dia: float
    capacidad_kg_ms_ha: float
    fraccion_remanente_minimo: float
    fraccion_reingreso: float


class CategoriaAnimal(TypedDict):
    id: str
    especie: str
    categoria_edad: str
    demanda_kg_ms_animal_dia: float


class Potrero(TypedDict):
    id: str
    nombre: str
    superficie_ha: float
    planta_id: str
    forraje_inicial_kg_ms: float


class Subgrupo(TypedDict):
    id: str
    categoria_animal_id: str
    cantidad: int


class Manada(TypedDict):
    """La reserva es el suplemento TOTAL del periodo; el motor calcula la ración diaria."""

    id: str
    nombre: str
    potrero_inicial_id: str
    subgrupos: list[Subgrupo]
    reserva_complemento_kg_ms: float


class Escenario(TypedDict):
    nombre: NotRequired[str]
    fecha_inicio: str
    duracion_dias: int
    plantas: list[Planta]
    categorias_animales: list[CategoriaAnimal]
    potreros: list[Potrero]
    manadas: list[Manada]


class Pesos(TypedDict):
    aprovechamiento: float
    uniformidad: float
    cumplimiento: float


class Parametros(TypedDict, total=False):
    """Se pueden omitir campos; el motor completa sus valores predeterminados."""

    tamano_poblacion: int
    generaciones: int
    probabilidad_cruza: float
    probabilidad_mutacion: float
    elitismo: int
    semilla: int
    pesos: Pesos


class Asignacion(TypedDict):
    dia: int
    manada_id: str
    potrero_id: str


class Estancia(TypedDict):
    manada_id: str
    potrero_id: str
    fecha_entrada: str
    fecha_salida: str
    duracion_dias: int


class ForrajeDiario(TypedDict):
    dia: int
    fecha: str
    potrero_id: str
    forraje_inicio_kg_ms: float
    consumo_kg_ms: float
    crecimiento_kg_ms: float
    forraje_fin_kg_ms: float


class AlimentacionDiaria(TypedDict):
    dia: int
    fecha: str
    manada_id: str
    subgrupo_id: str
    demanda_kg_ms: float
    pasto_kg_ms: float
    complemento_kg_ms: float
    faltante_kg_ms: float
    cumplimiento: float


class UsoPotrero(TypedDict):
    potrero_id: str
    consumo_total_kg_ms: float
    capacidad_referencia_kg_ms: float
    proporcion_uso: float | None


class Incumplimiento(TypedDict):
    dia: int
    tipo: str
    manada_id: str
    potrero_id: str
    descripcion: str


class Metricas(TypedDict):
    pasto_consumido_kg_ms: float
    desequilibrio_uso: float | None
    uniformidad: float | None
    cumplimiento_alimenticio: float
    aprovechamiento_normalizado: float
    complemento_consumido_kg_ms: float


class Plan(TypedDict):
    id: str
    puesto: int
    factible: bool
    aptitud: float
    metricas: Metricas
    calendario: list[Estancia]
    forraje_diario: list[ForrajeDiario]
    alimentacion_diaria: list[AlimentacionDiaria]
    uso_potreros: list[UsoPotrero]
    incumplimientos: list[Incumplimiento]


class RegistroGeneracion(TypedDict):
    generacion: int
    mejor_aptitud: float
    aptitud_promedio: float
    cantidad_factibles: int


class Resultado(TypedDict):
    estado: str
    mensajes: list[str]
    semilla: int
    historial: list[RegistroGeneracion]
    planes: list[Plan]
