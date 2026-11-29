"""API pública del motor; no depende de Streamlit ni de la interfaz."""

from motor.genetico import optimizar, preparar_parametros
from motor.simulacion import simular, validar_escenario

__all__ = ['optimizar', 'preparar_parametros', 'simular', 'validar_escenario']
