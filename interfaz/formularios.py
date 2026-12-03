"""Captura de periodo, plantas, potreros, manadas y parámetros.

Responsable: compañero de Karol. Los valores precargados salen de
datos/escenario_ejemplo.json (datos sintéticos).
"""

import datetime as dt
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from interfaz.validaciones import DURACION, MANADAS
from comun.reglas import formatear_cantidad, suplemento_diario
from motor.demanda import demanda_manada

RUTA_EJEMPLO = Path(__file__).resolve().parents[1] / "datos" / "escenario_ejemplo.json"
EJEMPLO = json.loads(RUTA_EJEMPLO.read_text(encoding="utf-8-sig"))
CATEGORIAS_ANIMALES = EJEMPLO["categorias_animales"]
# La tabla muestra "Bovino - Adulto"; el escenario guarda el ID.
ETIQUETAS = {f"{c['especie']} - {c['categoria_edad']}": c["id"] for c in CATEGORIAS_ANIMALES}
NOMBRES_CATEGORIAS = {v: k for k, v in ETIQUETAS.items()}

# Pesos fijos de la aptitud (sección 9)
PESOS = {"aprovechamiento": 0.35, "uniformidad": 0.25, "cumplimiento": 0.40}


def _registros(tabla):
    """DataFrame -> lista de diccionarios con tipos de Python (None si está vacío)."""
    def limpiar(valor):
        if pd.isna(valor):
            return None
        if isinstance(valor, str):
            return valor.strip()
        valor = valor.item() if hasattr(valor, "item") else valor
        # El motor exige enteros: 10.0 se envía como 10.
        if isinstance(valor, float) and valor.is_integer():
            return int(valor)
        return valor

    return [{k: limpiar(v) for k, v in fila.items()} for fila in tabla.to_dict("records")]


def capturar_periodo():
    col_nombre, col_fecha, col_duracion = st.columns([2, 1, 1])
    nombre = col_nombre.text_input("Nombre del escenario (opcional)", EJEMPLO.get("nombre", ""))
    inicio = dt.date.fromisoformat(EJEMPLO["fecha_inicio"])
    fecha = col_fecha.date_input("Fecha de inicio", inicio, format="DD/MM/YYYY")
    duracion = col_duracion.number_input(
        "Duración (días)", min_value=DURACION[0], max_value=DURACION[1],
        value=EJEMPLO["duracion_dias"], step=1
    )
    return nombre.strip(), fecha.isoformat() if fecha else None, int(duracion)


def mostrar_catalogo_plantas():
    """Catálogo fijo de consulta; devuelve copias de sus valores para el motor."""
    st.caption(
        "Catálogo fijo: estos valores solo se consultan. En Potreros puedes elegir la planta dominante. "
        "Los parámetros numéricos son valores definidos para la simulación."
    )
    plantas = [planta.copy() for planta in EJEMPLO["plantas"]]
    tabla = pd.DataFrame(plantas)
    for columna in ("fraccion_remanente_minimo", "fraccion_reingreso"):
        tabla[columna] = tabla[columna].map(lambda valor: f"{valor:.0%}")
    st.dataframe(
        tabla, hide_index=True,
        column_config={
            "id": "ID",
            "nombre": "Planta",
            "tasa_recuperacion_dia": st.column_config.NumberColumn("Tasa base (1/día)", format="%.3f"),
            "capacidad_kg_ms_ha": st.column_config.NumberColumn("Capacidad (kg MS/ha)", format="%.0f"),
            "fraccion_remanente_minimo": "Remanente mínimo",
            "fraccion_reingreso": "Umbral de reingreso",
        },
    )
    return plantas


def capturar_potreros(plantas):
    st.caption("De 3 a 10 potreros. Usa la última fila para agregar.")
    st.info(
        "Superficie en hectáreas: escribe, por ejemplo, 0.5 para 5 000 m² o 1 para 10 000 m². "
        "Forraje inicial: es el total de pasto del potrero en kg de materia seca, no kg por hectárea. "
        "Con el catálogo inicial, un ejemplo válido es 1 ha de Pangola con 1400 kg MS."
    )
    st.caption("Escribe solo números, con punto para decimales y sin unidades ni separadores de miles.")
    nombres = {p["id"]: p["nombre"] or p["id"] for p in plantas}
    tabla = st.data_editor(
        pd.DataFrame(EJEMPLO["potreros"]),
        key="tabla_potreros",
        num_rows="dynamic",
        hide_index=True,
        column_config={
            "id": st.column_config.TextColumn("ID", required=True),
            "nombre": st.column_config.TextColumn("Nombre", required=True),
            "superficie_ha": st.column_config.NumberColumn(
                "Superficie (ha)", min_value=0.0, required=True, format="%.4f",
                help="Ejemplo: 0.5 significa media hectárea (5 000 m²). Escribe el área en ha, no en m²."
            ),
            "planta_id": st.column_config.SelectboxColumn(
                "Planta dominante (ID)", options=list(nombres), required=True,
                help=", ".join(f"{i}: {n}" for i, n in nombres.items()),
            ),
            "forraje_inicial_kg_ms": st.column_config.NumberColumn(
                "Forraje inicial (kg MS)", min_value=0.0, required=True, format="%.2f",
                help="Ejemplo: 1400 para 1 ha de Pangola con el catálogo inicial. "
                     "La cantidad debe estar entre el remanente mínimo y la capacidad de tu potrero."
            ),
        },
    )
    return _registros(tabla)


def _capturar_subgrupos(manada_id, ejemplo):
    cantidades_iniciales = dict(ejemplo)
    seleccionadas = st.multiselect(
        "Especies y edades de esta manada", options=list(ETIQUETAS),
        default=list(cantidades_iniciales), key=f"categorias_{manada_id}",
        help="Cada combinación se elige una sola vez. Para más animales de la misma especie y edad, "
             "aumenta su cantidad. Puedes elegir la misma especie con edades diferentes.",
    )
    st.caption("Elige las especies y edades; después indica cuántos animales hay de cada una.")
    subgrupos = []
    columnas = st.columns(2)
    for indice, etiqueta in enumerate(seleccionadas):
        categoria = ETIQUETAS[etiqueta]
        cantidad = columnas[indice % 2].number_input(
            f"Cantidad: {etiqueta}", min_value=1, max_value=20, step=1,
            value=int(cantidades_iniciales.get(etiqueta, 1)), key=f"cantidad_{manada_id}_{categoria}",
        )
        subgrupos.append({
            "id": f"{manada_id}_{categoria}",
            "categoria_animal_id": categoria,
            "cantidad": int(cantidad),
        })

    total = sum(s["cantidad"] or 0 for s in subgrupos)
    st.caption(f"Total: {total:g} animales (permitido: 10 a 20).")
    return subgrupos


def capturar_manadas(potreros, duracion_dias):
    cuantas = st.number_input(
        "Número de manadas", min_value=MANADAS[0], max_value=MANADAS[1], value=2, step=1
    )
    ids_potreros = list(dict.fromkeys(p["id"] for p in potreros if p["id"]))

    manadas = []
    for indice in range(int(cuantas)):
        manada_id = f"M{indice + 1}"
        if indice < len(EJEMPLO["manadas"]):
            base = EJEMPLO["manadas"][indice]
        else:
            base = {
                "nombre": f"Manada {indice + 1}", "potrero_inicial_id": "P3",
                "reserva_complemento_kg_ms": 0.0,
                "subgrupos": [{"categoria_animal_id": "OV_ADULTO", "cantidad": 10}],
            }
        potrero = base["potrero_inicial_id"]
        grupos = [
            (NOMBRES_CATEGORIAS[g["categoria_animal_id"]], g["cantidad"])
            for g in base["subgrupos"]
        ]

        with st.container(border=True):
            st.subheader(manada_id)
            col1, col2, col3 = st.columns(3)
            nombre = col1.text_input("Nombre", base["nombre"], key=f"nombre_{manada_id}")
            inicial = col2.selectbox(
                "Potrero inicial",
                ids_potreros,
                index=ids_potreros.index(potrero) if potrero in ids_potreros else None,
                key=f"inicial_{manada_id}",
            )
            reserva = col3.number_input(
                "Suplemento total disponible (kg MS)", min_value=0.0,
                value=float(base["reserva_complemento_kg_ms"]), key=f"reserva_{manada_id}",
                help="Todo el alimento adicional apartado para esta manada durante el periodo. "
                     "El sistema lo divide entre los días. Escribe 0 si no usarás suplemento.",
            )
            subgrupos = _capturar_subgrupos(manada_id, grupos)
            catalogo = {c["id"]: c for c in CATEGORIAS_ANIMALES}
            demanda = demanda_manada({"subgrupos": subgrupos}, catalogo)
            diario = suplemento_diario(reserva, duracion_dias, demanda)
            st.caption(
                f"Reparto automático: {formatear_cantidad(reserva)} kg MS para {duracion_dias} días. "
                f"Suplemento por día: {formatear_cantidad(diario)} kg MS. "
                "El pasto debe cubrir la demanda restante."
            )
            sobrante = max(0.0, reserva - diario * duracion_dias)
            if sobrante > 1e-6:
                st.caption(
                    f"No se suministra más que la demanda diaria. "
                    f"Quedarán {formatear_cantidad(sobrante)} kg MS sin utilizar."
                )

        manadas.append({
            "id": manada_id,
            "nombre": nombre.strip(),
            "potrero_inicial_id": inicial,
            "subgrupos": subgrupos,
            "reserva_complemento_kg_ms": reserva,
        })

    with st.expander("Consumo por animal (catálogo fijo, supuestos de simulación)"):
        st.dataframe(
            pd.DataFrame(CATEGORIAS_ANIMALES).rename(columns={
                "id": "ID", "especie": "Especie", "categoria_edad": "Categoría",
                "demanda_kg_ms_animal_dia": "kg MS/animal/día",
            }),
            hide_index=True,
        )
    return manadas


def capturar_parametros():
    st.caption("Estos valores controlan la búsqueda de calendarios, no la cantidad de animales.")
    col1, col2, col3, col4 = st.columns(4)
    poblacion = col1.number_input("Población", min_value=2, value=60, step=1,
        help="Cantidad de calendarios candidatos en cada generación. Ejemplo: 60 calendarios.")
    generaciones = col2.number_input("Generaciones", min_value=1, value=100, step=1,
        help="Número de generaciones nuevas después de evaluar la población inicial.")
    cruza = col3.number_input("Prob. de cruza", 0.0, 1.0, 0.80, step=0.05,
        help="0.80 significa 80 % de probabilidad de combinar dos calendarios padres.")
    mutacion = col4.number_input("Prob. de mutación", 0.0, 1.0, 0.10, step=0.05,
        help="0.10 significa 10 % de probabilidad por hijo de cambiar un bloque de asignaciones.")
    st.caption("Configuración inicial: 60 calendarios, 100 generaciones, 80 % de cruza y 10 % de mutación.")
    with st.expander("Avanzado"):
        col5, col6 = st.columns(2)
        elitismo = col5.number_input("Elitismo", min_value=0, value=2, step=1,
            help="Número de mejores calendarios que pasan sin cambios. Debe ser menor que la población.")
        semilla = col6.number_input("Semilla", min_value=0, value=42, step=1,
            help="Permite repetir los resultados con los mismos datos y parámetros.")
    return {
        "tamano_poblacion": int(poblacion),
        "generaciones": int(generaciones),
        "probabilidad_cruza": float(cruza),
        "probabilidad_mutacion": float(mutacion),
        "elitismo": int(elitismo),
        "semilla": int(semilla),
        "pesos": dict(PESOS),
    }
