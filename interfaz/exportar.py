"""Descarga CSV de resultados. Responsable: compañero de Karol."""

import pandas as pd
import streamlit as st

TABLAS = ["calendario", "uso_potreros", "alimentacion_diaria", "forraje_diario",
          "incumplimientos"]


def tabla_metricas(planes):
    return pd.DataFrame([
        {"plan": p["puesto"], "factible": p["factible"], "aptitud": p["aptitud"],
         **p["metricas"]}
        for p in planes
    ])


def a_csv(tabla):
    # utf-8-sig para que Excel muestre bien los acentos
    return tabla.to_csv(index=False).encode("utf-8-sig")


def unir(planes, nombre):
    """Junta la misma tabla de todos los planes, con la columna 'plan'."""
    return pd.DataFrame(
        [{"plan": p["puesto"], **fila} for p in planes for fila in p[nombre]]
    )


def botones_descarga(planes):
    archivos = {"metricas": tabla_metricas(planes)}
    archivos.update({nombre: unir(planes, nombre) for nombre in TABLAS})
    for nombre, tabla in archivos.items():
        if not tabla.empty:
            st.download_button(f"Descargar {nombre}.csv", a_csv(tabla),
                               file_name=f"{nombre}.csv", mime="text/csv", key=f"csv_{nombre}")