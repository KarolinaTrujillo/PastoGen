"""Validación de los datos capturados. Responsable: compañero de Karol.

Límites de ACUERDOS_PASTOGEN.md (secciones 3, 5 y 12). Todas las funciones
reciben listas de diccionarios y devuelven una lista de mensajes de error.
El motor también debe validar lo que recibe.
"""

from math import isfinite
from numbers import Real

from comun.reglas import forraje_en_rango, formatear_cantidad

DURACION = (1, 60)
POTREROS = (3, 10)
MANADAS = (1, 3)
ANIMALES_POR_MANADA = (10, 20)


def _vacio(valor):
    # valor != valor solo es cierto para NaN (celdas vacías de la tabla)
    return valor is None or valor != valor or str(valor).strip() == ""


def _positivo(valor):
    return _no_negativo(valor) and valor > 0


def _no_negativo(valor):
    return (isinstance(valor, Real) and not isinstance(valor, bool)
            and isfinite(valor) and valor >= 0)


def validar_periodo(fecha_inicio, duracion_dias):
    errores = []
    if fecha_inicio is None:
        errores.append("Indica la fecha de inicio.")
    minimo, maximo = DURACION
    if duracion_dias is None or not minimo <= duracion_dias <= maximo:
        errores.append(f"La duración debe estar entre {minimo} y {maximo} días.")
    return errores


def validar_plantas(plantas):
    errores = []
    for planta in plantas:
        nombre = planta["id"] if _vacio(planta["nombre"]) else planta["nombre"]
        if _vacio(planta["nombre"]):
            errores.append(f"Planta {nombre}: falta el nombre.")
        if not _positivo(planta["tasa_recuperacion_dia"]):
            errores.append(f"Planta {nombre}: la tasa de recuperación debe ser mayor que 0.")
        if not _positivo(planta["capacidad_kg_ms_ha"]):
            errores.append(f"Planta {nombre}: la capacidad por hectárea debe ser mayor que 0.")
        minima = planta["fraccion_remanente_minimo"]
        reingreso = planta["fraccion_reingreso"]
        if _vacio(minima) or _vacio(reingreso) or not 0 < minima < reingreso < 1:
            errores.append(
                f"Planta {nombre}: debe cumplirse 0 < remanente mínimo < reingreso < 100 %."
            )
    return errores


def validar_potreros(potreros, plantas):
    errores = []
    minimo, maximo = POTREROS
    if not minimo <= len(potreros) <= maximo:
        errores.append(f"Debe haber entre {minimo} y {maximo} potreros (hay {len(potreros)}).")

    catalogo = {p["id"]: p for p in plantas}
    vistos = set()
    for numero, potrero in enumerate(potreros, start=1):
        prefijo = f"Potrero, fila {numero}"

        identificador = "" if _vacio(potrero["id"]) else str(potrero["id"]).strip()
        if not identificador:
            errores.append(f"{prefijo}: falta el identificador.")
        elif identificador.lower() in vistos:
            errores.append(f"{prefijo}: el identificador '{identificador}' está repetido.")
        vistos.add(identificador.lower())

        if _vacio(potrero["nombre"]):
            errores.append(f"{prefijo}: falta el nombre.")

        superficie = potrero["superficie_ha"]
        if not _positivo(superficie):
            errores.append(f"{prefijo}: la superficie debe ser mayor que 0.")

        planta = catalogo.get(potrero["planta_id"])
        if planta is None:
            errores.append(f"{prefijo}: selecciona una planta.")

        forraje = potrero["forraje_inicial_kg_ms"]
        if not _no_negativo(forraje):
            errores.append(f"{prefijo}: el forraje inicial debe ser 0 o mayor.")
            continue

        # R <= forraje inicial <= K (solo si planta y superficie son válidas)
        if planta is None or not _positivo(superficie) or validar_plantas([planta]):
            continue
        capacidad = superficie * planta["capacidad_kg_ms_ha"]
        remanente = capacidad * planta["fraccion_remanente_minimo"]
        if not forraje_en_rango(forraje, remanente, capacidad):
            errores.append(
                f"{prefijo}: el forraje inicial debe estar entre {formatear_cantidad(remanente)} "
                f"y {formatear_cantidad(capacidad)} kg MS."
            )
    return errores


def validar_manadas(manadas, potreros):
    errores = []
    minimo, maximo = MANADAS
    if not minimo <= len(manadas) <= maximo:
        errores.append(f"Debe haber entre {minimo} y {maximo} manadas.")

    if len(potreros) < 2 * len(manadas):
        errores.append(
            f"Con {len(manadas)} manada(s) se necesitan al menos {2 * len(manadas)} potreros."
        )

    ids_potreros = {str(p["id"]).strip() for p in potreros if not _vacio(p["id"])}
    iniciales = [m["potrero_inicial_id"] for m in manadas if m["potrero_inicial_id"]]
    if len(iniciales) != len(set(iniciales)):
        errores.append("Cada manada debe tener un potrero inicial distinto.")

    for manada in manadas:
        prefijo = f"Manada {manada['id']}"
        if _vacio(manada["nombre"]):
            errores.append(f"{prefijo}: falta el nombre.")
        if manada["potrero_inicial_id"] not in ids_potreros:
            errores.append(f"{prefijo}: selecciona su potrero inicial.")
        if not _no_negativo(manada["reserva_complemento_kg_ms"]):
            errores.append(f"{prefijo}: el suplemento total debe ser un número finito de 0 o mayor.")

        total = 0
        completos = True
        categorias_vistas = set()
        for numero, subgrupo in enumerate(manada["subgrupos"], start=1):
            cantidad = subgrupo["cantidad"]
            if _vacio(subgrupo["categoria_animal_id"]):
                errores.append(f"{prefijo}, fila {numero}: elige especie y categoría.")
                completos = False
            elif subgrupo["categoria_animal_id"] in categorias_vistas:
                errores.append(f"{prefijo}: no repitas especie y edad; modifica su cantidad.")
                completos = False
            categorias_vistas.add(subgrupo["categoria_animal_id"])
            if not _positivo(cantidad) or cantidad != int(cantidad):
                errores.append(
                    f"{prefijo}, fila {numero}: la cantidad debe ser un entero positivo."
                )
                completos = False
            else:
                total += int(cantidad)

        if not manada["subgrupos"]:
            errores.append(f"{prefijo}: agrega al menos un subgrupo.")
        elif completos:
            menor, mayor = ANIMALES_POR_MANADA
            if not menor <= total <= mayor:
                errores.append(
                    f"{prefijo}: debe tener entre {menor} y {mayor} animales (tiene {total})."
                )
    return errores


def validar_parametros(parametros):
    errores = []
    poblacion = parametros["tamano_poblacion"]
    if poblacion is None or poblacion < 2:
        errores.append("La población debe ser de al menos 2 calendarios.")
    if parametros["generaciones"] is None or parametros["generaciones"] < 1:
        errores.append("Debe haber al menos 1 generación.")
    for clave, nombre in (("probabilidad_cruza", "cruza"), ("probabilidad_mutacion", "mutación")):
        valor = parametros[clave]
        if valor is None or not 0 <= valor <= 1:
            errores.append(f"La probabilidad de {nombre} debe estar entre 0 y 1.")
    elitismo = parametros["elitismo"]
    if elitismo is None or elitismo < 0 or (poblacion is not None and elitismo >= poblacion):
        errores.append("El elitismo debe ser menor que la población.")
    if parametros["semilla"] is None or parametros["semilla"] < 0:
        errores.append("La semilla debe ser un entero de 0 o mayor.")
    return errores


def validar_escenario(escenario):
    potreros = escenario["potreros"]
    return (
        validar_periodo(escenario["fecha_inicio"], escenario["duracion_dias"])
        + validar_plantas(escenario["plantas"])
        + validar_potreros(potreros, escenario["plantas"])
        + validar_manadas(escenario["manadas"], potreros)
    )
