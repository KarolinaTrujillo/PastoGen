"""Simulación diaria conservativa, validación y evaluación de calendarios.

El simulador no compra alimento, no supera demandas y no ejecuta consumo
desde ocupaciones inválidas. Faltante alimenticio y no factibilidad son distintos.
"""

from collections import Counter
from datetime import date, timedelta
from math import isfinite
from numbers import Integral, Real

from comun.modelos import Asignacion, Escenario, Pesos, Plan
from comun.reglas import ajustar_forraje, forraje_en_rango, formatear_cantidad, suplemento_diario
from motor.demanda import demanda_subgrupo
from motor.metricas import (EPS, calcular_aptitud,
                            calcular_metricas, limites_potrero, referencias_aprovechables)
from motor.recuperacion import recuperar_forraje

Genoma = tuple[tuple[str, ...], ...]  # filas=días, columnas=manadas en orden del escenario


def _numero(valor, nombre: str, minimo: float = 0, estricto: bool = False) -> float:
    if isinstance(valor, bool) or not isinstance(valor, Real) or not isfinite(valor):
        raise ValueError(f'{nombre}: se requiere un número finito.')
    if valor < minimo or (estricto and valor == minimo):
        raise ValueError(f'{nombre}: valor fuera del rango permitido.')
    return float(valor)


def _entero(valor, nombre: str, minimo: int, maximo: int | None = None) -> int:
    if isinstance(valor, bool) or not isinstance(valor, Integral):
        raise ValueError(f'{nombre}: se requiere un número entero.')
    if valor < minimo or (maximo is not None and valor > maximo):
        raise ValueError(f'{nombre}: valor fuera del rango permitido.')
    return int(valor)


def _texto(valor, nombre: str) -> str:
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError(f'{nombre}: se requiere texto no vacío.')
    return valor


def _coleccion(valor, nombre: str) -> list:
    if not isinstance(valor, list) or not valor:
        raise ValueError(f'{nombre}: se requiere una lista no vacía.')
    return valor


def _indice(registros: list, nombre: str, campos: tuple[str, ...]) -> dict:
    indice = {}
    for registro in registros:
        if not isinstance(registro, dict):
            raise ValueError(f'{nombre}: cada registro debe ser un objeto.')
        for campo in ('id',) + campos:
            if campo not in registro:
                raise ValueError(f'{nombre}: falta el campo {campo}.')
        identificador = _texto(registro['id'], f'{nombre}.id')
        if identificador in indice:
            raise ValueError(f'{nombre}: identificador duplicado {identificador}.')
        indice[identificador] = registro
    return indice


def validar_escenario(escenario: Escenario) -> None:
    """Lanza ValueError con contexto; no modifica ni consolida datos silenciosamente."""
    if not isinstance(escenario, dict):
        raise ValueError('El escenario debe ser un objeto.')
    for campo in ('fecha_inicio', 'duracion_dias', 'plantas', 'categorias_animales', 'potreros', 'manadas'):
        if campo not in escenario:
            raise ValueError(f'Falta el campo {campo}.')
    inicio = _texto(escenario['fecha_inicio'], 'fecha_inicio')
    try:
        fecha = date.fromisoformat(inicio)
        if fecha.isoformat() != inicio:
            raise ValueError
        dias = _entero(escenario['duracion_dias'], 'duracion_dias', 1, 60)
        fecha + timedelta(days=dias - 1)
    except (ValueError, OverflowError) as error:
        raise ValueError('Fecha ISO o duración inválida; usar AAAA-MM-DD y 1–60 días.') from error
    plantas = _indice(_coleccion(escenario['plantas'], 'plantas'), 'plantas', (
        'nombre', 'tasa_recuperacion_dia', 'capacidad_kg_ms_ha',
        'fraccion_remanente_minimo', 'fraccion_reingreso'))
    for p in plantas.values():
        _texto(p['nombre'], 'planta.nombre')
        _numero(p['tasa_recuperacion_dia'], 'tasa_recuperacion_dia', estricto=True)
        _numero(p['capacidad_kg_ms_ha'], 'capacidad_kg_ms_ha', estricto=True)
        r = _numero(p['fraccion_remanente_minimo'], 'fraccion_remanente_minimo', estricto=True)
        h = _numero(p['fraccion_reingreso'], 'fraccion_reingreso', estricto=True)
        if not r < h < 1:
            raise ValueError('Planta: exigir 0 < remanente mínimo < reingreso < 1.')
    categorias = _indice(_coleccion(escenario['categorias_animales'], 'categorias_animales'),
                         'categorias_animales', ('especie', 'categoria_edad', 'demanda_kg_ms_animal_dia'))
    combinaciones = set()
    for c in categorias.values():
        especie = _texto(c['especie'], 'especie').strip().casefold()
        edad = _texto(c['categoria_edad'], 'categoria_edad').strip().casefold().replace('í', 'i')
        if edad not in ('cria', 'joven', 'adulto'):
            raise ValueError('categoria_edad: elegir Cría, Joven o Adulto.')
        if (especie, edad) in combinaciones:
            raise ValueError('El catálogo repite la misma especie y categoría de edad.')
        combinaciones.add((especie, edad))
        _numero(c['demanda_kg_ms_animal_dia'], 'demanda individual', estricto=True)
    potreros = _indice(_coleccion(escenario['potreros'], 'potreros'), 'potreros',
                       ('nombre', 'superficie_ha', 'planta_id', 'forraje_inicial_kg_ms'))
    _entero(len(potreros), 'cantidad de potreros', 3, 10)
    for p in potreros.values():
        _texto(p['nombre'], 'potrero.nombre')
        _numero(p['superficie_ha'], 'superficie_ha', estricto=True)
        if _texto(p['planta_id'], 'planta_id') not in plantas:
            raise ValueError(f'Planta inexistente en potrero {p["id"]}.')
        capacidad, minimo, _ = limites_potrero(p, plantas[p['planta_id']])
        _numero(capacidad, 'capacidad total', estricto=True)
        inicial = _numero(p['forraje_inicial_kg_ms'], 'forraje inicial')
        if not forraje_en_rango(inicial, minimo, capacidad):
            raise ValueError(
                f'Forraje inicial de {p["id"]}: debe estar entre {formatear_cantidad(minimo)} '
                f'y {formatear_cantidad(capacidad)} kg MS.')
    manadas = _indice(_coleccion(escenario['manadas'], 'manadas'), 'manadas',
                     ('nombre', 'potrero_inicial_id', 'subgrupos', 'reserva_complemento_kg_ms'))
    _entero(len(manadas), 'cantidad de manadas', 1, 3)
    if len(potreros) < 2 * len(manadas):
        raise ValueError('Se requieren al menos dos potreros por manada.')
    ubicaciones = set()
    for m in manadas.values():
        _texto(m['nombre'], 'manada.nombre')
        ubicacion = _texto(m['potrero_inicial_id'], 'potrero_inicial_id')
        if ubicacion not in potreros:
            raise ValueError(f'Ubicación inicial inexistente en {m["id"]}.')
        if ubicacion in ubicaciones:
            raise ValueError('Las ubicaciones iniciales de las manadas deben ser distintas.')
        ubicaciones.add(ubicacion)
        grupos = _indice(_coleccion(m['subgrupos'], 'subgrupos'), 'subgrupos', ('categoria_animal_id', 'cantidad'))
        categorias_usadas = set()
        cantidad = 0
        demanda = 0.0
        for g in grupos.values():
            categoria = _texto(g['categoria_animal_id'], 'categoria_animal_id')
            if categoria not in categorias:
                raise ValueError(f'Categoría animal inexistente en {m["id"]}.')
            if categoria in categorias_usadas:
                raise ValueError(f'Consolidar los subgrupos de categoría repetida en {m["id"]}.')
            categorias_usadas.add(categoria)
            cantidad += _entero(g['cantidad'], 'cantidad de animales', 1, 20)
            demanda += demanda_subgrupo(g, categorias)
        _entero(cantidad, f'animales de {m["id"]}', 10, 20)
        _numero(demanda, 'demanda de manada', estricto=True)
        _numero(m['reserva_complemento_kg_ms'], 'suplemento total disponible')
    _numero(dias * sum(sum(demanda_subgrupo(g, categorias) for g in m['subgrupos'])
                       for m in manadas.values()), 'demanda del periodo', estricto=True)


class _Contexto:
    """Datos precomputados e inmutables durante una ejecución del optimizador."""

    def __init__(self, escenario: Escenario):
        validar_escenario(escenario)
        self.escenario = escenario
        self.dias = escenario['duracion_dias']
        self.inicio = date.fromisoformat(escenario['fecha_inicio'])
        self.fechas = [(self.inicio + timedelta(days=d)).isoformat() for d in range(self.dias)]
        self.potreros = escenario['potreros']
        self.manadas = escenario['manadas']
        self.ids = tuple(p['id'] for p in self.potreros)
        self.indices = {p: i for i, p in enumerate(self.ids)}
        plantas = {p['id']: p for p in escenario['plantas']}
        self.limites = [limites_potrero(p, plantas[p['planta_id']]) for p in self.potreros]
        # Copias locales: normalizar redondeos sin cambiar los datos del usuario.
        self.potreros = [dict(p, forraje_inicial_kg_ms=ajustar_forraje(
            p['forraje_inicial_kg_ms'], limites[1], limites[0]))
            for p, limites in zip(self.potreros, self.limites)]
        self.tasas = [plantas[p['planta_id']]['tasa_recuperacion_dia'] for p in self.potreros]
        categorias = {c['id']: c for c in escenario['categorias_animales']}
        self.demandas_grupos = [[demanda_subgrupo(g, categorias) for g in m['subgrupos']] for m in self.manadas]
        self.demandas = [sum(grupos) for grupos in self.demandas_grupos]
        self.complementos_diarios = [suplemento_diario(m['reserva_complemento_kg_ms'], self.dias, demanda)
                                     for m, demanda in zip(self.manadas, self.demandas)]
        self.demanda_total = self.dias * sum(self.demandas)
        self.registros = self.dias * sum(len(m['subgrupos']) for m in self.manadas)
        self.referencias = referencias_aprovechables(escenario)


class _Estado:
    def __init__(self, contexto: _Contexto, detallado: bool = False):
        self.ctx = contexto
        self.detallado = detallado
        self.biomasa = [float(p['forraje_inicial_kg_ms']) for p in contexto.potreros]
        self.b0 = self.biomasa.copy()
        self.descanso = [0] * len(contexto.ids)
        self.ocupados_anterior: set[str] = set()
        self.previos = [m['potrero_inicial_id'] for m in contexto.manadas]
        self.admitidas = [False] * len(contexto.manadas)
        self.reservas = [float(m['reserva_complemento_kg_ms']) for m in contexto.manadas]
        self.consumos = dict.fromkeys(contexto.ids, 0.0)
        self.complemento = self.cumplimientos = 0.0
        self.numero_infracciones = 0
        self.infracciones = []
        self.forraje = []
        self.alimentacion = []

    def _infraccion(self, dia: int, j: int, pid: str, tipo: str, descripcion: str) -> None:
        self.numero_infracciones += 1
        if self.detallado:
            self.infracciones.append(dict(dia=dia, tipo=tipo, manada_id=self.ctx.manadas[j]['id'],
                                          potrero_id=pid, descripcion=descripcion))

    def avanzar(self, fila: tuple[str, ...], dia: int) -> None:
        ctx = self.ctx
        inicio = self.biomasa.copy()
        ocupacion = Counter(fila)
        ocupados = set(fila)
        admitidas = []
        for j, pid in enumerate(fila):
            i = ctx.indices[pid]
            entrada = dia == 0 or pid != self.previos[j] or not self.admitidas[j]
            valida = True
            if ocupacion[pid] > 1:
                valida = False
                self._infraccion(dia, j, pid, 'ocupacion_doble', 'Varias manadas programadas en el mismo potrero.')
            if entrada and inicio[i] + EPS < ctx.limites[i][2]:
                valida = False
                self._infraccion(dia, j, pid, 'entrada_anticipada', 'El potrero no alcanza el umbral de reingreso.')
            admitidas.append(valida)
            manada = ctx.manadas[j]
            demanda = ctx.demandas[j]
            complemento = min(ctx.complementos_diarios[j], self.reservas[j], demanda)
            self.reservas[j] = max(0.0, self.reservas[j] - complemento)
            self.complemento += complemento
            restante = max(0.0, demanda - complemento)
            disponible = max(0.0, self.biomasa[i] - ctx.limites[i][1])
            pasto = min(restante, disponible) if valida else 0.0
            self.biomasa[i] -= pasto
            self.consumos[pid] += pasto
            for g, demanda_g in zip(manada['subgrupos'], ctx.demandas_grupos[j]):
                complemento_g = complemento * demanda_g / demanda
                restante_g = max(0.0, demanda_g - complemento_g)
                pasto_g = pasto * restante_g / restante if restante > 0 else 0.0
                cumplimiento = min(1.0, max(0.0, (pasto_g + complemento_g) / demanda_g))
                self.cumplimientos += cumplimiento
                if self.detallado:
                    self.alimentacion.append(dict(
                        dia=dia, fecha=ctx.fechas[dia], manada_id=manada['id'], subgrupo_id=g['id'],
                        demanda_kg_ms=demanda_g, pasto_kg_ms=pasto_g, complemento_kg_ms=complemento_g,
                        faltante_kg_ms=max(0.0, demanda_g - pasto_g - complemento_g), cumplimiento=cumplimiento))
        for i, pid in enumerate(ctx.ids):
            crecimiento = 0.0
            consumo = max(0.0, inicio[i] - self.biomasa[i])
            if pid not in ocupados:
                if pid in self.ocupados_anterior:
                    self.b0[i] = inicio[i]
                    self.descanso[i] = 0
                self.descanso[i] += 1
                self.biomasa[i] = recuperar_forraje(self.b0[i], ctx.limites[i][0], ctx.tasas[i], self.descanso[i])
                crecimiento = max(0.0, self.biomasa[i] - inicio[i])
            if self.detallado:
                self.forraje.append(dict(dia=dia, fecha=ctx.fechas[dia], potrero_id=pid,
                                         forraje_inicio_kg_ms=inicio[i], consumo_kg_ms=consumo,
                                         crecimiento_kg_ms=crecimiento, forraje_fin_kg_ms=self.biomasa[i]))
        self.previos = list(fila)
        self.admitidas = admitidas
        self.ocupados_anterior = ocupados


def _calendario(ctx: _Contexto, genoma: Genoma) -> list[dict]:
    estancias = []
    for j, manada in enumerate(ctx.manadas):
        inicio = 0
        for dia in range(1, ctx.dias + 1):
            if dia == ctx.dias or genoma[dia][j] != genoma[inicio][j]:
                estancias.append(dict(manada_id=manada['id'], potrero_id=genoma[inicio][j],
                                      fecha_entrada=ctx.fechas[inicio], fecha_salida=ctx.fechas[dia - 1],
                                      duracion_dias=dia - inicio))
                inicio = dia
    return estancias


def _evaluar(ctx: _Contexto, genoma: Genoma, pesos: Pesos, detallado: bool = False) -> dict:
    estado = _Estado(ctx, detallado)
    for dia, fila in enumerate(genoma):
        estado.avanzar(fila, dia)
    metricas = calcular_metricas(estado.consumos, ctx.referencias, ctx.demanda_total,
                                estado.cumplimientos, ctx.registros, estado.complemento)
    aptitud = calcular_aptitud(metricas, pesos)
    if not detallado:
        return {'numero_incumplimientos': estado.numero_infracciones, 'aptitud': aptitud}
    return dict(id='PLAN1', puesto=1, factible=estado.numero_infracciones == 0, aptitud=aptitud,
                metricas=metricas, calendario=_calendario(ctx, genoma), forraje_diario=estado.forraje,
                alimentacion_diaria=estado.alimentacion, incumplimientos=estado.infracciones,
                uso_potreros=[dict(potrero_id=p, consumo_total_kg_ms=estado.consumos[p],
                                   capacidad_referencia_kg_ms=r,
                                   proporcion_uso=estado.consumos[p] / r if r > 0 else None)
                              for p, r in ctx.referencias.items()])


def simular(escenario: Escenario, asignaciones: list[Asignacion], pesos: Pesos | None = None) -> Plan:
    """Evalúa un calendario manual. Las asignaciones pueden venir en cualquier orden.

    Entradas incompletas, duplicadas o con referencias inexistentes: ValueError.
    Calendario completo con conflictos o entradas anticipadas: Plan no factible.
    """
    ctx = _Contexto(escenario)
    if not isinstance(asignaciones, list):
        raise ValueError('Las asignaciones deben ser una lista.')
    indices_m = {m['id']: j for j, m in enumerate(ctx.manadas)}
    filas = [[None] * len(ctx.manadas) for _ in range(ctx.dias)]
    for a in asignaciones:
        if not isinstance(a, dict) or not {'dia', 'manada_id', 'potrero_id'} <= a.keys():
            raise ValueError('Asignación sin dia, manada_id o potrero_id.')
        dia = _entero(a['dia'], 'día de asignación', 0, ctx.dias - 1)
        mid = _texto(a['manada_id'], 'manada_id')
        pid = _texto(a['potrero_id'], 'potrero_id')
        if mid not in indices_m or pid not in ctx.indices:
            raise ValueError('Asignación con manada o potrero inexistente.')
        j = indices_m[mid]
        if filas[dia][j] is not None:
            raise ValueError('Asignación duplicada para la misma manada y día.')
        filas[dia][j] = pid
    if any(None in fila for fila in filas):
        raise ValueError('Debe existir exactamente una asignación por manada y día.')
    # Importación local para compartir la validación de pesos sin ciclo al importar módulos.
    from motor.genetico import preparar_parametros
    parametros = preparar_parametros({'pesos': pesos} if pesos is not None else None)
    return _evaluar(ctx, tuple(tuple(f) for f in filas), parametros['pesos'], detallado=True)
