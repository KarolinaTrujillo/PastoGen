"""Punto de entrada de PastoGen. Ejecutar con Streamlit."""

import streamlit as st

from interfaz import formularios, resultados
from interfaz.validaciones import validar_escenario, validar_parametros
from motor import optimizar

AVISO = (
    "Escenario de demostración con datos sintéticos. Las demandas animales y los "
    "parámetros de crecimiento se utilizan para verificar el funcionamiento del "
    "algoritmo y no constituyen recomendaciones de manejo ganadero."
)


def capturar():
    """Dibuja la configuración y devuelve (escenario, parametros)."""
    periodo, plantas_tab, potreros_tab, manadas_tab, algoritmo = st.tabs(
        ["1. Periodo", "2. Plantas", "3. Potreros", "4. Manadas", "5. Algoritmo"]
    )
    with periodo:
        nombre, fecha_inicio, duracion = formularios.capturar_periodo()
    with plantas_tab:
        plantas = formularios.capturar_plantas()
    with potreros_tab:
        potreros = formularios.capturar_potreros(plantas)
    with manadas_tab:
        manadas = formularios.capturar_manadas(potreros)
    with algoritmo:
        parametros = formularios.capturar_parametros()

    escenario = {
        "nombre": nombre,
        "fecha_inicio": fecha_inicio,
        "duracion_dias": duracion,
        "plantas": plantas,
        "categorias_animales": formularios.CATEGORIAS_ANIMALES,
        "potreros": potreros,
        "manadas": manadas,
    }
    return escenario, parametros


def ejecutar(escenario, parametros):
    try:
        with st.spinner("Generando planes..."):
            st.session_state["resultado"] = optimizar(escenario, parametros)
    except ValueError as error:  # entradas rechazadas por el motor
        st.error(f"El motor rechazó los datos: {error}")


def main():
    st.set_page_config(page_title="PastoGen", page_icon="🌱", layout="wide")
    st.title("PastoGen")
    st.caption("Planificación de pastoreo mediante algoritmos genéticos")
    st.info(AVISO)

    escenario, parametros = capturar()
    errores = validar_escenario(escenario) + validar_parametros(parametros)

    # Si cambian los datos, el resultado anterior deja de ser válido.
    entrada = (escenario, parametros)
    if st.session_state.get("entrada") != entrada:
        st.session_state.pop("resultado", None)
        st.session_state["entrada"] = entrada

    st.divider()
    if errores:
        st.error("Corrige lo siguiente:\n\n" + "\n".join(f"- {e}" for e in errores))
    if st.button("Generar planes", type="primary", disabled=bool(errores)):
        ejecutar(escenario, parametros)

    if "resultado" in st.session_state:
        resultados.mostrar(st.session_state["resultado"], escenario)

    if not errores:
        with st.expander("Ver datos que se enviarán al motor"):
            st.json({"escenario": escenario, "parametros": parametros}, expanded=False)


if __name__ == "__main__":
    main()