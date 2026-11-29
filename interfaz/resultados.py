"""Calendarios, métricas, faltantes y restricciones incumplidas.

Responsable: compañero de Karol. No realiza cálculos propios del motor.
"""

import pandas as pd
import streamlit as st

from interfaz import exportar, graficas


def _comparativa(planes):
    tabla = exportar.tabla_metricas(planes).rename(columns={
        "plan": "Plan", "factible": "Factible", "aptitud": "Aptitud",
        "pasto_consumido_kg_ms": "Pasto (kg MS)",
        "desequilibrio_uso": "Desequilibrio",
        "uniformidad": "Uniformidad",
        "cumplimiento_alimenticio": "Cumplimiento",
        "aprovechamiento_normalizado": "Aprovechamiento",
        "complemento_consumido_kg_ms": "Complemento (kg MS)",
    })
    st.dataframe(tabla, hide_index=True)


def _detalle(plan, escenario):
    if not plan["factible"]:
        st.warning("Este plan NO es factible: revisa los incumplimientos.")

    st.subheader("Calendario")
    st.caption("La fecha de salida es el último día ocupado.")
    st.dataframe(pd.DataFrame(plan["calendario"]), hide_index=True)

    st.subheader("Faltantes de alimento")
    comida = pd.DataFrame(plan["alimentacion_diaria"])
    faltantes = comida[comida["faltante_kg_ms"] > 1e-6]
    if faltantes.empty:
        st.success("Sin faltantes.")
    else:
        st.warning(f"Faltante total: {faltantes['faltante_kg_ms'].sum():.1f} kg MS")
        st.dataframe(faltantes, hide_index=True)

    st.subheader("Restricciones incumplidas")
    if plan["incumplimientos"]:
        st.dataframe(pd.DataFrame(plan["incumplimientos"]), hide_index=True)
    else:
        st.success("Ninguna.")

    st.subheader("Alimentación por subgrupo")
    categorias = {c["id"]: c for c in escenario["categorias_animales"]}
    opciones = {}
    for manada in escenario["manadas"]:
        for grupo in manada["subgrupos"]:
            categoria = categorias[grupo["categoria_animal_id"]]
            etiqueta = (f"{manada['nombre']} ({manada['id']}) · "
                        f"{categoria['especie']} {categoria['categoria_edad']}")
            opciones[etiqueta] = (manada["id"], grupo["id"])
    elegido = st.selectbox("Subgrupo", list(opciones))
    st.plotly_chart(graficas.alimentacion(plan, *opciones[elegido]))

    st.subheader("Forraje por potrero")
    st.plotly_chart(graficas.forraje(plan, escenario))


def mostrar(resultado, escenario):
    st.header("Resultados")
    for mensaje in resultado["mensajes"]:
        st.info(mensaje)
    planes = resultado["planes"]
    if not planes:
        st.warning("El motor no devolvió planes.")
        return
    if len(planes) < 3:
        st.warning(f"Solo se encontraron {len(planes)} plan(es) distinto(s).")

    st.subheader("Comparación de planes")
    _comparativa(planes)
    st.subheader("Evolución de la aptitud")
    st.plotly_chart(graficas.aptitud(resultado["historial"]))
    st.subheader("Uso proporcional de los potreros")
    st.plotly_chart(graficas.uso_potreros(planes))

    puesto = st.radio("Ver detalle del plan", [p["puesto"] for p in planes], horizontal=True)
    _detalle(next(p for p in planes if p["puesto"] == puesto), escenario)

    with st.expander("Descargar CSV"):
        exportar.botones_descarga(planes)