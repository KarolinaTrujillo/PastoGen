"""Reglas pequeñas compartidas para que la captura y el motor coincidan."""

TOLERANCIA_FORRAJE = 1e-6  # kg MS; únicamente para diferencias de redondeo


def forraje_en_rango(valor, minimo, capacidad):
    return minimo - TOLERANCIA_FORRAJE <= valor <= capacidad + TOLERANCIA_FORRAJE


def ajustar_forraje(valor, minimo, capacidad):
    """Después de validar, llevar una diferencia de redondeo al límite exacto."""
    return min(capacidad, max(minimo, valor))


def suplemento_diario(total, dias, demanda):
    """Reparto uniforme del total del periodo, sin superar la demanda diaria."""
    if dias <= 0 or total < 0 or demanda < 0:
        raise ValueError('Periodo, suplemento o demanda inválidos.')
    return min(total / dias, demanda)


def formatear_cantidad(valor):
    """Cantidad legible, sin notación científica; espacios para separar miles."""
    return f'{valor:,.6f}'.rstrip('0').rstrip('.').replace(',', ' ')
