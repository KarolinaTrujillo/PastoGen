"""Demanda fija por categoría: especie y edad, en kg MS/día."""

from comun.modelos import CategoriaAnimal, Escenario, Manada, Subgrupo


def demanda_subgrupo(subgrupo: Subgrupo, categorias: dict[str, CategoriaAnimal]) -> float:
    return float(subgrupo['cantidad'] * categorias[subgrupo['categoria_animal_id']]['demanda_kg_ms_animal_dia'])


def demanda_manada(manada: Manada, categorias: dict[str, CategoriaAnimal]) -> float:
    return sum(demanda_subgrupo(g, categorias) for g in manada['subgrupos'])


def demanda_total_periodo(escenario: Escenario) -> float:
    categorias = {c['id']: c for c in escenario['categorias_animales']}
    return escenario['duracion_dias'] * sum(demanda_manada(m, categorias) for m in escenario['manadas'])
