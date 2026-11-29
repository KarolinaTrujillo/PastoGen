"""Gráficas de aptitud, forraje, uso proporcional y alimentación.

Responsable: compañero de Karol. Solo dibuja las tablas que devuelve el motor.
"""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from motor.metricas import limites_potrero

AZUL, NARANJA, VERDE = "#2a78d6", "#eb6834", "#1baf7a"


def aptitud(historial):
    datos = pd.DataFrame(historial)
    figura = go.Figure()
    for columna, nombre, color in (
        ("mejor_aptitud", "Mejor", AZUL), ("aptitud_promedio", "Promedio", NARANJA)
    ):
        figura.add_scatter(x=datos["generacion"], y=datos[columna], name=nombre,
                           line={"color": color, "width": 2})
    figura.update_layout(xaxis_title="Generación", yaxis_title="Aptitud",
                         hovermode="x unified")
    return figura


def uso_potreros(planes):
    figura = go.Figure()
    for plan, color in zip(planes, (AZUL, NARANJA, VERDE)):
        datos = pd.DataFrame(plan["uso_potreros"])
        figura.add_bar(x=datos["potrero_id"], y=datos["proporcion_uso"],
                       name=f"Plan {plan['puesto']}", marker_color=color)
    figura.update_layout(barmode="group", xaxis_title="Potrero",
                         yaxis_title="Proporción de uso (consumo / referencia)")
    return figura


def forraje(plan, escenario):
    datos = pd.DataFrame(plan["forraje_diario"])
    plantas = {p["id"]: p for p in escenario["plantas"]}
    potreros = escenario["potreros"]
    figura = make_subplots(
        rows=len(potreros), cols=1, shared_xaxes=True,
        subplot_titles=[f"{p['id']} · {p['nombre']}" for p in potreros],
    )
    for fila, potrero in enumerate(potreros, start=1):
        propio = datos[datos["potrero_id"] == potrero["id"]]
        figura.add_scatter(x=propio["fecha"], y=propio["forraje_fin_kg_ms"], row=fila, col=1,
                           name="Forraje al final del día", showlegend=fila == 1,
                           line={"color": AZUL, "width": 2})
        _, minimo, reingreso = limites_potrero(potrero, plantas[potrero["planta_id"]])
        for valor, nombre, estilo in (
            (minimo, "Remanente mínimo", "dot"), (reingreso, "Umbral de reingreso", "dash")
        ):
            figura.add_scatter(x=propio["fecha"], y=[valor] * len(propio), row=fila, col=1,
                               name=nombre, showlegend=fila == 1, mode="lines",
                               line={"color": "#898781", "width": 1.5, "dash": estilo})
    figura.update_yaxes(title_text="kg MS", rangemode="tozero")
    figura.update_layout(height=220 * len(potreros) + 80)
    return figura


def alimentacion(plan, manada_id, subgrupo_id):
    datos = pd.DataFrame(plan["alimentacion_diaria"])
    datos = datos[(datos["manada_id"] == manada_id) & (datos["subgrupo_id"] == subgrupo_id)]
    figura = go.Figure()
    figura.add_bar(x=datos["fecha"], y=datos["pasto_kg_ms"], name="Pasto", marker_color=VERDE)
    figura.add_bar(x=datos["fecha"], y=datos["complemento_kg_ms"], name="Complemento",
                   marker_color=NARANJA)
    figura.add_scatter(x=datos["fecha"], y=datos["demanda_kg_ms"], name="Demanda",
                       mode="lines", line={"color": AZUL, "width": 2})
    figura.update_layout(barmode="stack", yaxis_title="kg MS", hovermode="x unified")
    return figura