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
    # > 0 giro a la izquierda, < 0 a la derecha, 0 alineados
    return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])


def segments_intersect(p1, p2, q1, q2):
    # test clasico con orientaciones: los extremos de cada segmento quedan a
    # lados distintos del otro segmento
    d1 = orientation(q1, q2, p1)
    d2 = orientation(q1, q2, p2)
    d3 = orientation(p1, p2, q1)
    d4 = orientation(p1, p2, q2)
    return d1 * d2 < 0 and d3 * d4 < 0


def point_in_polygon(p, polygon):
    # ray casting: cuento cuantos lados corta una semirrecta horizontal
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
    # un tramo es valido si no corta ningun lado de ninguna zona no-fly
    # y su punto medio no cae dentro (caso de ir de esquina a esquina por dentro)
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
    # riesgo = km recorridos ponderados por la cercania a zonas sensibles
    # (1 en el centro de la zona, 0 en su borde)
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
    # Grafo de visibilidad: puntos de entrega + esquinas de las zonas no-fly,
    # con arista entre dos nodos si se ven (tema de interseccion de segmentos).
    # Dijkstra desde cada punto da el camino factible mas corto entre cada
    # par de puntos, rodeando las zonas si hace falta.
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
    # route empieza en el hub (0) y no repite el 0 al final.
    # Devuelve (distancia, riesgo, recargas) o None si la bateria no llega.
    # Regla de recarga: al pasar por una estacion se recarga solo si la bateria
    # que queda no alcanza para llegar a la siguiente estacion de la ruta.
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
    return all(x <= y for x, y in zip(a, b)) and any(x < y for x, y in zip(a, b))


def pareto_add(front, objectives, route):
    # front: lista de (objetivos, ruta) sin dominados entre si
    for f, _ in front:
        if dominates(f, objectives) or f == objectives:
            return front
    front = [(f, r) for f, r in front if not dominates(objectives, f)]
    front.append((objectives, list(route)))
    return front


# ---------------------------------------------------------------- medidas

def normalize(points, ideal, nadir):
    return [((d - ideal[0]) / (nadir[0] - ideal[0]), (r - ideal[1]) / (nadir[1] - ideal[1]))
            for d, r in points]


def hypervolume(points, ref=(1.1, 1.1)):
    # area dominada en (distancia, riesgo) normalizados hasta el punto de referencia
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
    # distancia media entre cada par de soluciones (en el espacio normalizado)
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
    # circuito hamiltoniano: sale del hub y visita cada destino una sola vez
    assert route[0] == 0, "route must start at the hub"
    assert sorted(route) == list(range(n)), "route must visit every point once"


def print_front(front):
    print("| distance km | risk | recharges | route |")
    print("|---|---|---|---|")
    for (d, r, c), route in sorted(front):
        print(f"| {d:.1f} | {r:.1f} | {c} | {' '.join(map(str, route + [0]))} |")
