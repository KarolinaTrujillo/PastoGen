"""Algoritmo genético reproducible con selección por factibilidad y aptitud."""

from math import isclose
from random import Random

from comun.modelos import Escenario, Parametros, Resultado
from motor.metricas import EPS, PESOS_PREDETERMINADOS, clave_evaluacion
from motor.simulacion import Genoma, _Contexto, _Estado, _entero, _evaluar, _numero


def preparar_parametros(parametros: Parametros | None = None) -> Parametros:
    """Completa valores por defecto y rechaza configuraciones ambiguas o no finitas."""
    if parametros is not None and not isinstance(parametros, dict):
        raise ValueError('Los parámetros deben ser un objeto.')
    p = dict(tamano_poblacion=60, generaciones=100, probabilidad_cruza=0.80,
             probabilidad_mutacion=0.10, elitismo=2, semilla=42,
             pesos=PESOS_PREDETERMINADOS.copy())
    if parametros:
        desconocidos = set(parametros) - set(p)
        if desconocidos:
            raise ValueError(f'Parámetros desconocidos: {", ".join(sorted(desconocidos))}.')
        p.update(parametros)
    _entero(p['tamano_poblacion'], 'tamano_poblacion', 2)
    _entero(p['generaciones'], 'generaciones', 1)
    _entero(p['elitismo'], 'elitismo', 0, p['tamano_poblacion'] - 1)
    _entero(p['semilla'], 'semilla', 0)
    for campo in ('probabilidad_cruza', 'probabilidad_mutacion'):
        if _numero(p[campo], campo) > 1:
            raise ValueError(f'{campo}: debe estar entre cero y uno.')
    pesos = p['pesos']
    if not isinstance(pesos, dict) or set(pesos) != set(PESOS_PREDETERMINADOS):
        raise ValueError('pesos: incluir aprovechamiento, uniformidad y cumplimiento.')
    pesos = {k: _numero(v, f'peso {k}') for k, v in pesos.items()}
    if not isclose(sum(pesos.values()), 1.0, abs_tol=1e-9, rel_tol=0):
        raise ValueError('Los pesos deben sumar uno.')
    if pesos['aprovechamiento'] + pesos['cumplimiento'] <= 0:
        raise ValueError('Aprovechamiento y cumplimiento no pueden tener ambos peso cero.')
    p['pesos'] = pesos
    return p


def cruzar(a: Genoma, b: Genoma, rng: Random) -> tuple[Genoma, Genoma]:
    """Corte después de un día, compartido por todas las columnas/manadas."""
    if len(a) < 2:
        return a, b
    corte = rng.randrange(1, len(a))
    return a[:corte] + b[corte:], b[:corte] + a[corte:]


def reparar_ocupacion(genoma: Genoma, potreros: tuple[str, ...], rng: Random) -> Genoma:
    filas = []
    for fila in genoma:
        usados = set()
        nueva = list(fila)
        for j, pid in enumerate(fila):
            if pid in usados:
                nueva[j] = rng.choice([p for p in potreros if p not in usados])
            usados.add(nueva[j])
        filas.append(tuple(nueva))
    return tuple(filas)


def mutar(genoma: Genoma, potreros: tuple[str, ...], rng: Random) -> Genoma:
    inicio = rng.randrange(len(genoma))
    largo = rng.randint(1, min(3, len(genoma) - inicio))
    manada = rng.randrange(len(genoma[0]))
    destino = rng.choice([p for p in potreros if p != genoma[inicio][manada]])
    filas = [list(fila) for fila in genoma]
    for dia in range(inicio, inicio + largo):
        filas[dia][manada] = destino
    return reparar_ocupacion(tuple(tuple(f) for f in filas), potreros, rng)


def _crear_calendario(ctx: _Contexto, rng: Random, continuidad: float) -> Genoma:
    """Inicialización guiada con aleatoriedad: favorece entradas posibles y permanencia.

    Usa el mismo estado diario que la evaluación. Si no hay destino válido, genera
    un candidato marcado posteriormente como no factible; no inventa excepciones.
    """
    estado = _Estado(ctx)
    filas = []
    for dia in range(ctx.dias):
        fila = [None] * len(ctx.manadas)
        usados = set()
        orden = list(range(len(ctx.manadas)))
        rng.shuffle(orden)
        for j in orden:
            libres = [p for p in ctx.ids if p not in usados]
            aptos = []
            for pid in libres:
                i = ctx.indices[pid]
                permanece = dia > 0 and pid == estado.previos[j] and estado.admitidas[j]
                if permanece or estado.biomasa[i] + EPS >= ctx.limites[i][2]:
                    aptos.append(pid)
            complemento = min(ctx.manadas[j]['complemento_kg_ms_dia'], estado.reservas[j], ctx.demandas[j])
            demanda = max(0.0, ctx.demandas[j] - complemento)
            suficientes = [p for p in aptos if estado.biomasa[ctx.indices[p]] - ctx.limites[ctx.indices[p]][1] + EPS >= demanda]
            anterior = estado.previos[j]
            if anterior in suficientes and (dia == 0 or estado.admitidas[j]) and rng.random() < continuidad:
                destino = anterior
            else:
                destino = rng.choice(suficientes or aptos or libres)
            fila[j] = destino
            usados.add(destino)
        filas.append(tuple(fila))
        estado.avanzar(tuple(fila), dia)
    return tuple(filas)


def optimizar(escenario: Escenario, parametros: Parametros | None = None) -> Resultado:
    """Devuelve tablas JSON listas para la interfaz; no modifica los argumentos.

    Entradas inválidas -> ValueError. La generación 0 es la población inicial;
    se registran después tantas generaciones nuevas como indique el parámetro.
    No encontrar soluciones factibles no es un error de ejecución.
    """
    p = preparar_parametros(parametros)
    ctx = _Contexto(escenario)
    rng = Random(p['semilla'])
    pesos = p['pesos']
    # Guardar solo puntajes en caché; las tablas detalladas se generan para los 3 finalistas.
    cache: dict[Genoma, tuple[int, float]] = {}
    archivo: list[Genoma] = []

    def evaluar(genoma):
        if genoma not in cache:
            resumen = _evaluar(ctx, genoma, pesos)
            cache[genoma] = resumen['numero_incumplimientos'], resumen['aptitud']
        return cache[genoma]

    def clave(genoma):
        infracciones, aptitud = evaluar(genoma)
        return clave_evaluacion(infracciones, aptitud)

    poblacion = [_crear_calendario(ctx, rng, 0.65 + 0.35 * rng.random())
                 for _ in range(p['tamano_poblacion'])]
    historial = []
    for generacion in range(p['generaciones'] + 1):
        poblacion.sort(key=clave, reverse=True)
        # dict conserva un desempate determinista por orden de descubrimiento.
        candidatos = list(dict.fromkeys(archivo + poblacion))
        archivo = sorted(candidatos, key=clave, reverse=True)[:3]
        puntuaciones = [evaluar(g) for g in poblacion]
        historial.append(dict(generacion=generacion, mejor_aptitud=puntuaciones[0][1],
                              aptitud_promedio=sum(a for _, a in puntuaciones) / len(puntuaciones),
                              cantidad_factibles=sum(n == 0 for n, _ in puntuaciones)))
        if generacion == p['generaciones']:
            break

        def torneo():
            return max(rng.sample(poblacion, min(3, len(poblacion))), key=clave)

        siguiente = poblacion[:p['elitismo']]
        while len(siguiente) < p['tamano_poblacion']:
            a, b = torneo(), torneo()
            hijos = cruzar(a, b, rng) if rng.random() < p['probabilidad_cruza'] else (a, b)
            for hijo in hijos:
                if rng.random() < p['probabilidad_mutacion']:
                    hijo = mutar(hijo, ctx.ids, rng)
                siguiente.append(hijo)
                if len(siguiente) == p['tamano_poblacion']:
                    break
        poblacion = siguiente
    planes = []
    for puesto, genoma in enumerate(archivo, 1):
        plan = _evaluar(ctx, genoma, pesos, detallado=True)
        plan.update(id=f'PLAN{puesto}', puesto=puesto)
        planes.append(plan)
    mensajes = []
    if len(planes) < 3:
        mensajes.append(f'Se encontraron {len(planes)} calendarios distintos; no se duplicaron resultados.')
    if not any(plan['factible'] for plan in planes):
        mensajes.append('No se encontraron calendarios factibles; revisar los incumplimientos y la configuración.')
    elif not all(plan['factible'] for plan in planes):
        mensajes.append('Algunos planes no son factibles; consultar sus incumplimientos.')
    excluidos = [pid for pid, referencia in ctx.referencias.items() if referencia == 0]
    if excluidos:
        mensajes.append('Potreros excluidos de uniformidad por referencia cero: ' + ', '.join(excluidos) + '.')
    if sum(r > 0 for r in ctx.referencias.values()) < 2:
        mensajes.append('Uniformidad no evaluable: su peso se redistribuyó entre aprovechamiento y cumplimiento.')
    if any(f['faltante_kg_ms'] > EPS for plan in planes for f in plan['alimentacion_diaria']):
        mensajes.append('Hay faltantes de alimento en los planes mostrados; factible no significa alimentación completa.')
    mensajes.append('Demandas y parámetros del ejemplo son sintéticos; no constituyen recomendaciones ganaderas.')
    return dict(estado='completado', mensajes=mensajes, semilla=p['semilla'], historial=historial, planes=planes)
