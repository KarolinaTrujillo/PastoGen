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

1. Configurar periodo, potreros, manadas y parámetros; consultar el catálogo fijo de plantas.
2. Pulsar **Generar planes**.
3. Consultar resultados y descargar los CSV.

La superficie se captura en hectáreas (0.5 ha = 5 000 m²) y el forraje inicial
en kg totales de materia seca. Los encabezados incluyen ayudas y ejemplos.
Cada combinación de especie y edad se selecciona una sola vez por manada;
la cantidad indica cuántos animales de esa categoría hay.

El catálogo de plantas es de solo lectura: Estrella africana, Pangola y Guinea.
Sus tasas base son 0.12, 0.08 y 0.05 por día, respectivamente, y sus capacidades
son 1500, 1800 y 2000 kg MS/ha. En las tres se conserva un remanente mínimo del
30 % y se permite el reingreso al alcanzar el 70 %. Estos números son parámetros
de simulación, no recomendaciones agronómicas. El usuario elige la planta de
cada potrero, pero no modifica el catálogo desde la aplicación.

Para cada manada se ingresa únicamente el **suplemento total disponible durante
el periodo**. El sistema calcula `mínimo(total / días, demanda diaria)` y lo
distribuye uniformemente, sin superar la reserva ni la necesidad de alimento.
Si sobra suplemento, no se utiliza. Cambiar la duración recalcula la ración.
En el JSON de entrada se conserva `reserva_complemento_kg_ms`; el antiguo campo
`complemento_kg_ms_dia` ya no forma parte del contrato.

La interfaz y el motor comparten una tolerancia de 0.000001 kg MS para redondeos
en los límites iniciales del forraje. El motor ajusta esas diferencias al límite
exacto antes de simular, sin modificar el escenario capturado.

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
