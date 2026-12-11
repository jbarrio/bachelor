#!/usr/bin/env python3
# Codigo comun a los tres enfoques: lectura de la instancia .json, geometria
# (interseccion de segmentos y punto en poligono), grafo de visibilidad,
# matrices de pesos w = <distancia, riesgo, consumo>, evaluacion de una ruta
# (con recargas de bateria) y medidas de la frontera de Pareto.

import heapq
import json
import math

RISK_STEP = 0.1        # km entre muestras al calcular el riesgo de un tramo
CONSUMPTION_RISK = 0.5 # el riesgo tambien gasta bateria (rodeos, viento entre edificios...)


def load_instance(path):
    with open(path) as f:
        return json.load(f)


# ---------------------------------------------------------------- geometria

def orientation(p, q, r):
    """Producto vectorial (q - p) x (r - p).

    > 0 si p -> q -> r gira a la izquierda, < 0 si gira a la derecha y 0 si
    los tres puntos estan alineados.
    """
    return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])


def segments_intersect(p1, p2, q1, q2):
    """True si los segmentos p1-p2 y q1-q2 se cortan en un punto interior.

    Test clasico con orientaciones: se cortan si los extremos de cada segmento
    quedan a lados distintos del otro (d1 y d2 de signo contrario, y d3 y d4
    tambien). Los contactos en un extremo o los segmentos alineados no cuentan
    como corte, y por eso las esquinas de las zonas se desplazan hacia fuera.
    """
    d1 = orientation(q1, q2, p1)
    d2 = orientation(q1, q2, p2)
    d3 = orientation(p1, p2, q1)
    d4 = orientation(p1, p2, q2)
    return d1 * d2 < 0 and d3 * d4 < 0


def point_in_polygon(p, polygon):
    """True si p esta dentro del poligono (ray casting).

    Lanza una semirrecta horizontal hacia la derecha desde p y cuenta cuantos
    lados corta: un numero impar de cortes significa que p esta dentro.
    """
    inside = False
    n = len(polygon)
    for i in range(n):
        a = polygon[i]
        b = polygon[(i + 1) % n]
        if (a[1] > p[1]) != (b[1] > p[1]):
            x = a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if p[0] < x:
                inside = not inside
    return inside


def visible(a, b, polygons):
    """True si el tramo a-b se puede volar sin entrar en ninguna zona no-fly.

    No puede cortar ningun lado de ninguna zona, y ademas su punto medio no
    puede caer dentro de una, que es el caso de ir de una esquina a otra de la
    misma zona por dentro (ahi no se corta ningun lado).
    """
    for polygon in polygons:
        n = len(polygon)
        for i in range(n):
            if segments_intersect(a, b, polygon[i], polygon[(i + 1) % n]):
                return False
        middle = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if point_in_polygon(middle, polygon):
            return False
    return True


def segment_risk(a, b, zones):
    """Riesgo del tramo a-b: km recorridos ponderados por la cercania a las zonas.

    Muestrea el tramo cada RISK_STEP km y, por cada zona sensible (x, y, radio),
    suma 1 - distancia/radio por el trozo recorrido: vale 1 en el centro de la
    zona y 0 a partir del borde.
    """
    length = math.dist(a, b)
    steps = max(1, int(length / RISK_STEP))
    risk = 0.0
    for k in range(steps):
        t = (k + 0.5) / steps
        p = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        for x, y, r in zones:
            risk += max(0.0, 1 - math.dist(p, (x, y)) / r) * length / steps
    return risk


def corners(polygon, margin=0.05):
    # esquinas un poco hacia fuera para que el dron pueda pasar rozandolas
    cx = sum(p[0] for p in polygon) / len(polygon)
    cy = sum(p[1] for p in polygon) / len(polygon)
    result = []
    for x, y in polygon:
        dx = x - cx
        dy = y - cy
        d = math.hypot(dx, dy)
        result.append((x + margin * dx / d, y + margin * dy / d))
    return result


def build_matrices(instance):
    """Matrices N x N de distancia, riesgo y consumo entre cada par de puntos.

    Grafo de visibilidad: los nodos son los puntos de entrega mas las esquinas
    de las zonas no-fly, con arista entre dos nodos si se ven (test de
    interseccion de segmentos). Un Dijkstra desde cada punto da el camino
    factible mas corto hasta los demas, rodeando las zonas si hace falta, y
    sobre ese camino se suman el riesgo y el consumo.
    Coste: O(V^2 * lados) la visibilidad y O(N * V^2 log V) los Dijkstra.
    """
    points = [tuple(p) for p in instance["points"]]
    polygons = instance["nofly"]
    nodes = points + [c for polygon in polygons for c in corners(polygon)]
    total = len(nodes)
    graph = [[] for _ in range(total)]
    for i in range(total):
        for j in range(i + 1, total):
            if visible(nodes[i], nodes[j], polygons):
                d = math.dist(nodes[i], nodes[j])
                graph[i].append((j, d))
                graph[j].append((i, d))

    n = len(points)
    dist = [[0.0] * n for _ in range(n)]
    risk = [[0.0] * n for _ in range(n)]
    cons = [[0.0] * n for _ in range(n)]
    for i in range(n):
        best = [math.inf] * total
        parent = [-1] * total
        best[i] = 0.0
        heap = [(0.0, i)]
        while heap:
            d, u = heapq.heappop(heap)
            if d > best[u]:
                continue
            for v, w in graph[u]:
                if d + w < best[v]:
                    best[v] = d + w
                    parent[v] = u
                    heapq.heappush(heap, (d + w, v))
        for j in range(n):
            if i == j:
                continue
            # reconstruyo el camino para sumarle el riesgo tramo a tramo
            r = 0.0
            v = j
            while v != i:
                r += segment_risk(nodes[parent[v]], nodes[v], instance["zones"])
                v = parent[v]
            dist[i][j] = best[j]
            risk[i][j] = r
            cons[i][j] = best[j] + CONSUMPTION_RISK * r
    return {"dist": dist, "risk": risk, "cons": cons}


# ---------------------------------------------------------------- rutas

def evaluate(route, instance, m):
    """Objetivos (distancia, riesgo, recargas) de una ruta, o None si no es viable.

    route empieza en el hub (0) y no repite el 0 al final. El dron sale con la
    bateria llena y, al pasar por una estacion, solo recarga si lo que le queda
    no le llega hasta la siguiente estacion de la ruta. Si en algun tramo la
    bateria baja de 0, la ruta no es viable. Coste O(N).
    """
    battery = instance["battery"]
    stations = set(instance["stations"])
    stations.add(0)
    full = route + [0]
    level = battery
    recharges = 0
    dist = 0.0
    risk = 0.0
    for k in range(len(full) - 1):
        a = full[k]
        b = full[k + 1]
        if k > 0 and a in stations:
            need = 0.0
            j = k
            while True:
                need += m["cons"][full[j]][full[j + 1]]
                j += 1
                if full[j] in stations:
                    break
            if level < need:
                level = battery
                recharges += 1
        level -= m["cons"][a][b]
        if level < 0:
            return None
        dist += m["dist"][a][b]
        risk += m["risk"][a][b]
    # redondeo para que la misma ruta en sentido contrario no salga dos veces
    return (round(dist, 3), round(risk, 3), recharges)


def dominates(a, b):
    """True si a domina a b: no es peor en ningun objetivo y es mejor en alguno."""
    return all(x <= y for x, y in zip(a, b)) and any(x < y for x, y in zip(a, b))


def pareto_add(front, objectives, route):
    """Intenta meter una solucion en la frontera y devuelve la frontera nueva.

    front es una lista de (objetivos, ruta) sin dominados entre si. Si algun
    punto domina a la solucion (o es igual), no entra; si entra, se quitan los
    puntos a los que domina. Coste O(|F|).
    """
    for f, _ in front:
        if dominates(f, objectives) or f == objectives:
            return front
    front = [(f, r) for f, r in front if not dominates(objectives, f)]
    front.append((objectives, list(route)))
    return front


# ---------------------------------------------------------------- medidas

def normalize(points, ideal, nadir):
    """Lleva (distancia, riesgo) a [0, 1] con el mejor (ideal) y el peor (nadir) valor."""
    return [((d - ideal[0]) / (nadir[0] - ideal[0]), (r - ideal[1]) / (nadir[1] - ideal[1]))
            for d, r in points]


def hypervolume(points, ref=(1.1, 1.1)):
    """Area del plano (distancia, riesgo) normalizado que domina la frontera hasta ref.

    Ordena los puntos por distancia, se queda con los que bajan el riesgo y
    suma los rectangulos que forma cada uno con el anterior y el punto de
    referencia. Con ref = (1,1; 1,1) el maximo teorico es 1,21.
    """
    front2 = []
    for p in sorted(set(points)):
        if not front2 or p[1] < front2[-1][1]:
            front2.append(p)
    hv = 0.0
    previous_y = ref[1]
    for x, y in front2:
        if x < ref[0] and y < previous_y:
            hv += (ref[0] - x) * (previous_y - y)
            previous_y = y
    return hv


def diversity(points):
    """Distancia media entre cada par de soluciones, en el espacio normalizado."""
    if len(points) < 2:
        return 0.0
    total = 0.0
    pairs = 0
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            total += math.dist(points[i], points[j])
            pairs += 1
    return total / pairs


def check_route(route, n):
    """Comprueba que la ruta es un circuito hamiltoniano que sale del hub."""
    assert route[0] == 0, "route must start at the hub"
    assert sorted(route) == list(range(n)), "route must visit every point once"


def print_front(front):
    print("| distance km | risk | recharges | route |")
    print("|---|---|---|---|")
    for (d, r, c), route in sorted(front):
        print(f"| {d:.1f} | {r:.1f} | {c} | {' '.join(map(str, route + [0]))} |")
