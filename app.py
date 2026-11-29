"""Entrada de Streamlit. Responsable: compañero de Karol."""

import streamlit as st


def main():
    st.set_page_config(page_title="PastoGen", page_icon="🌱", layout="wide")
    st.title("PastoGen")
    st.caption("Planificación de pastoreo mediante algoritmos genéticos")
    st.info("Estructura inicial: los formularios y el motor están pendientes de implementar.")
    st.markdown(
        "Objetivos: aprovechamiento del pasto, uniformidad de uso "
        "y cumplimiento de necesidades alimenticias."
    )


if __name__ == "__main__":
    main()
