#!/usr/bin/env python3
# Enfoque 3: simulated annealing con movimientos 2-opt.
# Para cada peso distancia/riesgo minimiza un coste escalar (con las recargas
# como desempate y una penalizacion fuerte si la bateria no llega). Todas las
# rutas factibles que acepta por el camino se guardan en la frontera de Pareto.

import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import common

WEIGHTS = [0.0, 0.25, 0.5, 0.75, 1.0]
ITERATIONS = 4000
T_START = 0.1
T_END = 0.0001
PENALTY = 10.0
SEED = 2026


def metaheuristic(instance, m, seed=SEED, iterations=ITERATIONS, weights=WEIGHTS):
    """Simulated annealing con 2-opt y archivo de Pareto.

    Para cada peso w parte de una ruta aleatoria y hace iterations pasos. Cada
    vecino invierte un tramo de la ruta (2-opt); se acepta siempre si mejora
    el coste y, si empeora, con probabilidad exp(-delta / T), con T bajando de
    forma geometrica de T_START a T_END. Toda ruta viable aceptada entra en la
    frontera, no solo la ultima de cada peso. Coste
    O(len(weights) * iterations * (N + |F|)).
    """
    rnd = random.Random(seed)
    n = len(instance["points"])
    # escalas para que distancia y riesgo pesen parecido en el coste
    scale_d = sum(map(sum, m["dist"])) / (n - 1)
    scale_r = sum(map(sum, m["risk"])) / (n - 1) or 1.0
    alpha = (T_END / T_START) ** (1 / iterations)
    front = []

    for w in weights:
        def cost(route):
            """Coste escalar: w*d + (1-w)*r normalizados + 0,01 * recargas como desempate."""
            result = common.evaluate(route, instance, m)
            if result is None:
                # ruta inviable por bateria: penalizo, pero guio por distancia
                d = sum(m["dist"][a][b] for a, b in zip(route, route[1:] + [0]))
                return PENALTY + d / scale_d, None
            d, r, c = result
            return w * d / scale_d + (1 - w) * r / scale_r + 0.01 * c, result

        route = [0] + rnd.sample(range(1, n), n - 1)
        current, result = cost(route)
        if result is not None:
            front = common.pareto_add(front, result, route)
        t = T_START
        for _ in range(iterations):
            # 2-opt: invierto el tramo entre i y j
            i, j = sorted(rnd.sample(range(1, n), 2))
            candidate = route[:i] + route[i:j + 1][::-1] + route[j + 1:]
            value, result = cost(candidate)
            if value < current or rnd.random() < math.exp((current - value) / t):
                route = candidate
                current = value
                if result is not None:
                    front = common.pareto_add(front, result, route)
            t *= alpha
    return front


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 metaheuristic/metaheuristic.py <instance.json> [seed]")
        sys.exit(1)
    instance = common.load_instance(sys.argv[1])
    m = common.build_matrices(instance)
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else SEED
    common.print_front(metaheuristic(instance, m, seed))
