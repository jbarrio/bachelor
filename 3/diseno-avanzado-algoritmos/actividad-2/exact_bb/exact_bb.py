#!/usr/bin/env python3
# Enfoque 1: branch-and-bound multiobjetivo.
# Recorre en profundidad todos los circuitos que salen del hub, guarda la
# frontera de Pareto (distancia, riesgo, recargas) y poda una rama cuando su
# cota inferior ya esta dominada por algun punto de la frontera.
# Si se llega a MAX_NODES la busqueda se corta y la frontera ya no es exacta.

import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import common

MAX_NODES = 1000000


def exact_bb(instance, m, max_nodes=MAX_NODES):
    """Branch-and-bound multiobjetivo. Devuelve (frontera, nodos explorados, cortado).

    Busqueda en profundidad sobre las rutas parciales que salen del hub, con
    tres podas:
    - cota de distancia y riesgo: lo acumulado mas, por cada vertice que aun
      tiene que salir (el actual y los no visitados), su arista de salida mas
      barata. Es valida porque en lo que queda de circuito cada uno de ellos
      usa exactamente una arista de salida;
    - cota de recargas: con la misma cota del consumo C, como el dron sale
      lleno y cada recarga da como mucho otra bateria, K >= ceil(C / B) - 1.
      Si un punto de la frontera es <= que las tres cotas, la rama esta
      dominada;
    - bateria: entre dos estaciones seguidas no se recarga, asi que si el
      tramo desde la ultima estacion ya gasta mas de B la rama no es viable.
    Si cortado es False la frontera es la exacta. En el peor caso el arbol
    tiene del orden de N! nodos; cada nodo cuesta O(N log N + |F|).
    """
    n = len(instance["points"])
    battery = instance["battery"]
    stations = set(instance["stations"])
    # cota: cada vertice que falta por salir (el actual y los no visitados)
    # usara al menos su arista de salida mas barata
    min_d = [min(m["dist"][i][j] for j in range(n) if j != i) for i in range(n)]
    min_r = [min(m["risk"][i][j] for j in range(n) if j != i) for i in range(n)]
    min_c = [min(m["cons"][i][j] for j in range(n) if j != i) for i in range(n)]

    front = []
    nodes = 0
    cut = False
    route = [0]
    visited = [False] * n
    visited[0] = True

    def search(d, r, c, rest_d, rest_r, rest_c, since_station):
        """Expande la ruta parcial actual.

        d, r, c: distancia, riesgo y consumo acumulados; rest_*: suma de las
        aristas de salida mas baratas de los no visitados; since_station:
        consumo desde la ultima estacion.
        """
        nonlocal front, nodes, cut
        nodes += 1
        if nodes > max_nodes:
            cut = True
            return
        last = route[-1]
        if len(route) == n:
            result = common.evaluate(route, instance, m)
            if result is not None:
                front = common.pareto_add(front, result, route)
            return

        lb_d = d + min_d[last] + rest_d
        lb_r = r + min_r[last] + rest_r
        lb_c = c + min_c[last] + rest_c
        # con la bateria llena al salir, cada recarga da como mucho otra bateria
        lb_recharges = max(0, math.ceil(lb_c / battery) - 1)
        for (fd, fr, fc), _ in front:
            if fd <= lb_d and fr <= lb_r and fc <= lb_recharges:
                return

        # primero los vecinos mas cercanos, asi aparecen antes buenas soluciones
        candidates = [v for v in range(n) if not visited[v]]
        candidates.sort(key=lambda v: m["dist"][last][v])
        for v in candidates:
            # entre dos estaciones seguidas no se puede recargar: si el tramo
            # desde la ultima estacion ya gasta mas de una bateria, la rama no sirve
            spent = since_station + m["cons"][last][v]
            if spent > battery:
                continue
            visited[v] = True
            route.append(v)
            search(d + m["dist"][last][v], r + m["risk"][last][v],
                   c + m["cons"][last][v],
                   rest_d - min_d[v], rest_r - min_r[v], rest_c - min_c[v],
                   0.0 if v in stations else spent)
            route.pop()
            visited[v] = False
            if cut:
                return

    search(0.0, 0.0, 0.0, sum(min_d[1:]), sum(min_r[1:]), sum(min_c[1:]), 0.0)
    return front, nodes, cut


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python3 exact_bb/exact_bb.py <instance.json>")
        sys.exit(1)
    instance = common.load_instance(sys.argv[1])
    m = common.build_matrices(instance)
    front, nodes, cut = exact_bb(instance, m)
    print("Explored nodes:", nodes,
          "(cut, not exact)" if cut else "(complete, exact front)")
    common.print_front(front)
