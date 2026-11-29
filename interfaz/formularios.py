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


def capturar_plantas():
    st.caption("Parámetros editables. Las fracciones van de 0 a 1 (0.30 = 30 %).")
    numero = st.column_config.NumberColumn
    tabla = st.data_editor(
        pd.DataFrame(EJEMPLO["plantas"]),
        key="tabla_plantas",
        hide_index=True,
        disabled=["id"],
        column_config={
            "id": "ID",
            "nombre": st.column_config.TextColumn("Planta", required=True),
            "tasa_recuperacion_dia": numero("Tasa base (1/día)", min_value=0.0, format="%.3f"),
            "capacidad_kg_ms_ha": numero("Capacidad (kg MS/ha)", min_value=0.0),
            "fraccion_remanente_minimo": numero("Remanente mínimo", min_value=0.0, max_value=1.0),
            "fraccion_reingreso": numero("Reingreso", min_value=0.0, max_value=1.0),
        },
    )
    return _registros(tabla)


def capturar_potreros(plantas):
    st.caption("De 3 a 10 potreros. Usa la última fila para agregar.")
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
                "Superficie (ha)", min_value=0.0, required=True
            ),
            "planta_id": st.column_config.SelectboxColumn(
                "Planta dominante (ID)", options=list(nombres), required=True,
                help=", ".join(f"{i}: {n}" for i, n in nombres.items()),
            ),
            "forraje_inicial_kg_ms": st.column_config.NumberColumn(
                "Forraje inicial (kg MS)", min_value=0.0, required=True
            ),
        },
    )
    return _registros(tabla)


def _capturar_subgrupos(manada_id, ejemplo):
    tabla = st.data_editor(
        pd.DataFrame(ejemplo, columns=["categoria", "cantidad"]),
        key=f"subgrupos_{manada_id}",
        num_rows="dynamic",
        hide_index=True,
        column_config={
            "categoria": st.column_config.SelectboxColumn(
                "Especie y categoría", options=list(ETIQUETAS), required=True
            ),
            "cantidad": st.column_config.NumberColumn(
                "Cantidad", min_value=1, step=1, required=True
            ),
        },
    )

    # Las categorías repetidas se suman en un solo subgrupo (sección 4).
    subgrupos, por_categoria = [], {}
    for fila in _registros(tabla):
        categoria = ETIQUETAS.get(fila["categoria"])
        cantidad = fila["cantidad"]
        previo = por_categoria.get(categoria)
        if previo and cantidad and previo["cantidad"]:
            previo["cantidad"] += cantidad
            continue
        subgrupo = {
            "id": f"{manada_id}_{categoria}",
            "categoria_animal_id": categoria,
            "cantidad": cantidad,
        }
        subgrupos.append(subgrupo)
        if categoria:
            por_categoria[categoria] = subgrupo

    total = sum(s["cantidad"] or 0 for s in subgrupos)
    st.caption(f"Total: {total:g} animales (permitido: 10 a 20).")
    return subgrupos


def capturar_manadas(potreros):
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
                "complemento_kg_ms_dia": 0.0, "reserva_complemento_kg_ms": 0.0,
                "subgrupos": [{"categoria_animal_id": "OV_ADULTO", "cantidad": 10}],
            }
        potrero = base["potrero_inicial_id"]
        grupos = [
            (NOMBRES_CATEGORIAS[g["categoria_animal_id"]], g["cantidad"])
            for g in base["subgrupos"]
        ]

        with st.container(border=True):
            st.subheader(manada_id)
            col1, col2, col3, col4 = st.columns(4)
            nombre = col1.text_input("Nombre", base["nombre"], key=f"nombre_{manada_id}")
            inicial = col2.selectbox(
                "Potrero inicial",
                ids_potreros,
                index=ids_potreros.index(potrero) if potrero in ids_potreros else None,
                key=f"inicial_{manada_id}",
            )
            diario = col3.number_input(
                "Complemento (kg MS/día)", min_value=0.0,
                value=float(base["complemento_kg_ms_dia"]), key=f"diario_{manada_id}"
            )
            reserva = col4.number_input(
                "Reserva (kg MS)", min_value=0.0,
                value=float(base["reserva_complemento_kg_ms"]), key=f"reserva_{manada_id}"
            )
            subgrupos = _capturar_subgrupos(manada_id, grupos)

        manadas.append({
            "id": manada_id,
            "nombre": nombre.strip(),
            "potrero_inicial_id": inicial,
            "subgrupos": subgrupos,
            "complemento_kg_ms_dia": diario,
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
    col1, col2, col3, col4 = st.columns(4)
    poblacion = col1.number_input("Población", min_value=2, value=60, step=1)
    generaciones = col2.number_input("Generaciones", min_value=1, value=100, step=1)
    cruza = col3.number_input("Prob. de cruza", 0.0, 1.0, 0.80, step=0.05)
    mutacion = col4.number_input("Prob. de mutación", 0.0, 1.0, 0.10, step=0.05)
    with st.expander("Avanzado"):
        col5, col6 = st.columns(2)
        elitismo = col5.number_input("Elitismo", min_value=0, value=2, step=1)
        semilla = col6.number_input("Semilla", min_value=0, value=42, step=1)
    return {
        "tamano_poblacion": int(poblacion),
        "generaciones": int(generaciones),
        "probabilidad_cruza": float(cruza),
        "probabilidad_mutacion": float(mutacion),
        "elitismo": int(elitismo),
        "semilla": int(semilla),
        "pesos": dict(PESOS),
    }