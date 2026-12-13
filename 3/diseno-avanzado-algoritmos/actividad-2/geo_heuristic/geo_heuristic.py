#!/usr/bin/env python3
# Enfoque 2: heuristica geometrica.
# Parte de la envolvente convexa de los puntos (el contorno exterior del mapa)
# y va insertando el resto de destinos donde menos coste anaden (insercion mas
# barata). Los costes salen del grafo de visibilidad, asi que todos los tramos
# esquivan las zonas no-fly. Repitiendo con varios pesos distancia/riesgo se
# obtiene una aproximacion a la frontera de Pareto.

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import common

WEIGHTS = [0.0, 0.25, 0.5, 0.75, 1.0]


def convex_hull(points):
    """Indices de la envolvente convexa (cadena monotona de Andrew), O(N log N).

    Ordena los puntos por x y construye la cadena inferior y la superior,
    quitando el ultimo punto mientras no se gire a la izquierda.
    """
    order = sorted(range(len(points)), key=lambda i: points[i])
    lower = []
    upper = []
    for i in order:
        while len(lower) >= 2 and common.orientation(
                points[lower[-2]], points[lower[-1]], points[i]) <= 0:
            lower.pop()
        lower.append(i)
    for i in reversed(order):
        while len(upper) >= 2 and common.orientation(
                points[upper[-2]], points[upper[-1]], points[i]) <= 0:
            upper.pop()
        upper.append(i)
    return lower[:-1] + upper[:-1]


def insertion_tour(points, cost):
    """Circuito por insercion mas barata a partir de la envolvente, O(N^3).

    En cada paso prueba todos los destinos que faltan en todas las posiciones
    del circuito y mete el que menos coste anade: cost[a][v] + cost[v][b] -
    cost[a][b]. Devuelve el circuito empezando por el hub.
    """
    tour = convex_hull(points)
    remaining = [i for i in range(len(points)) if i not in tour]
    while remaining:
        best = None
        for v in remaining:
            for k in range(len(tour)):
                a = tour[k]
                b = tour[(k + 1) % len(tour)]
                extra = cost[a][v] + cost[v][b] - cost[a][b]
                if best is None or extra < best[0]:
                    best = (extra, v, k + 1)
        tour.insert(best[2], best[1])
        remaining.remove(best[1])
    start = tour.index(0)
    return tour[start:] + tour[:start]


def geo_heuristic(instance, m, weights=WEIGHTS):
    """Frontera aproximada: un circuito por cada peso w de w*d + (1-w)*r normalizados.

    Cada circuito se evalua tambien en sentido contrario como comprobacion: con
    la regla de recarga de common.evaluate da los mismos objetivos.
    Coste O(len(weights) * N^3).
    """
    points = [tuple(p) for p in instance["points"]]
    n = len(points)
    max_d = max(max(row) for row in m["dist"])
    max_r = max(max(row) for row in m["risk"]) or 1.0
    front = []
    for w in weights:
        cost = [[w * m["dist"][i][j] / max_d + (1 - w) * m["risk"][i][j] / max_r
                 for j in range(n)]
                for i in range(n)]
        route = insertion_tour(points, cost)
        # comprobacion: el sentido contrario da los mismos objetivos (d, r y c son
        # simetricos y la regla de recarga no depende del sentido)
        for candidate in (route, [0] + route[1:][::-1]):
            result = common.evaluate(candidate, instance, m)
            if result is not None:
                front = common.pareto_add(front, result, candidate)
    return front


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python3 geo_heuristic/geo_heuristic.py <instance.json>")
        sys.exit(1)
    instance = common.load_instance(sys.argv[1])
    m = common.build_matrices(instance)
    common.print_front(geo_heuristic(instance, m))
