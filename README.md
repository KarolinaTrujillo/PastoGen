# PastoGen

Planificación de pastoreo mediante algoritmos genéticos. Requiere Python 3.11 o más reciente.

> Escenario de demostración con datos sintéticos. No constituye una recomendación de manejo ganadero.

## Instalación y ejecución

Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Uso

1. Revisar periodo, plantas, potreros, manadas y parámetros.
2. Pulsar **Generar planes**.
3. Consultar resultados y descargar los CSV.

## Estructura

- `app.py` e `interfaz/`: captura y resultados.
- `motor/`: simulación y algoritmo genético.
- `comun/modelos.py`: contrato de datos.
- `datos/`: escenario y resultado de ejemplo.

## Objetivos

- Maximizar el aprovechamiento del pasto.
- Minimizar las diferencias de uso entre potreros.
- Maximizar el cumplimiento de las necesidades alimenticias.

## Alcance

- Periodo de 1 a 60 días.
- De 3 a 10 potreros, con al menos dos por manada.
- De 1 a 3 manadas, cada una con 10 a 20 animales.
- Una planta dominante por potrero y condiciones ambientales constantes.

## Tecnologías

Python, Streamlit, pandas y Plotly. El algoritmo genético está implementado directamente en Python.

## Integrantes

- Karolina Trujillo: motor de simulación y algoritmo genético.
- Ivan: interfaz, validaciones y resultados.
