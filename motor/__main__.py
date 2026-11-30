"""Demostración del motor sin interfaz: python -m motor --generaciones 20."""

import argparse
import json
from pathlib import Path

from motor import optimizar


def main():
    parser = argparse.ArgumentParser(description='Ejecutar el motor de PastoGen sin Streamlit.')
    parser.add_argument('--escenario', type=Path,
                        default=Path(__file__).resolve().parents[1] / 'datos' / 'escenario_ejemplo.json')
    parser.add_argument('--poblacion', type=int, default=60)
    parser.add_argument('--generaciones', type=int, default=100)
    parser.add_argument('--semilla', type=int, default=42)
    parser.add_argument('--salida', type=Path, help='Guardar el resultado real completo como JSON.')
    args = parser.parse_args()
    try:
        escenario = json.loads(args.escenario.read_text(encoding='utf-8-sig'))
        resultado = optimizar(escenario, dict(tamano_poblacion=args.poblacion,
                                             generaciones=args.generaciones, semilla=args.semilla))
        if args.salida:
            args.salida.write_text(json.dumps(resultado, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    except (OSError, ValueError) as error:
        parser.exit(2, f'Error: {error}\n')
    resumen = dict(estado=resultado['estado'], mensajes=resultado['mensajes'],
                   planes=[dict(id=p['id'], factible=p['factible'], aptitud=p['aptitud'], metricas=p['metricas'])
                           for p in resultado['planes']])
    print(json.dumps(resumen, ensure_ascii=True, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
