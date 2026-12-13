#!/usr/bin/env python3
# Genera las instancias .json: un mapa de 20 x 20 km con el hub en el centro,
# N destinos (uno de cada cuatro con estacion de recarga), zonas no-fly
# rectangulares y zonas sensibles circulares (colegios, hospitales...).

import json
import math
import os
import random
import sys

SIZE = 20.0
SEED = 2026


def inside_rect(p, rect, margin=0.0):
    x0, y0, x1, y1 = rect
    return x0 - margin <= p[0] <= x1 + margin and y0 - margin <= p[1] <= y1 + margin


def generate(n, nofly=3, zones=4, seed=SEED):
    rnd = random.Random(seed + n)
    hub = (SIZE / 2, SIZE / 2)

    rects = []
    while len(rects) < nofly:
        w = rnd.uniform(2, 4)
        h = rnd.uniform(2, 4)
        x0 = rnd.uniform(1, SIZE - 1 - w)
        y0 = rnd.uniform(1, SIZE - 1 - h)
        rect = (x0, y0, x0 + w, y0 + h)
        # que no tapen el hub ni se solapen entre ellas
        if inside_rect(hub, rect, 1.0):
            continue
        if any(not (rect[2] + 1 < r[0] or r[2] + 1 < rect[0]
                    or rect[3] + 1 < r[1] or r[3] + 1 < rect[1])
               for r in rects):
            continue
        rects.append(rect)

    points = [hub]
    while len(points) < n + 1:
        p = (round(rnd.uniform(0.5, SIZE - 0.5), 2),
             round(rnd.uniform(0.5, SIZE - 0.5), 2))
        if any(inside_rect(p, r, 0.3) for r in rects):
            continue
        if any(math.dist(p, q) < 1.0 for q in points):
            continue
        points.append(p)

    circles = []
    for _ in range(zones):
        circles.append([round(rnd.uniform(2, SIZE - 2), 2),
                        round(rnd.uniform(2, SIZE - 2), 2),
                        round(rnd.uniform(3, 5), 2)])

    return {
        "name": f"n{n}",
        "seed": seed + n,
        "destinations": n,
        "points": [list(p) for p in points],
        "stations": [i for i in range(1, n + 1) if i % 4 == 0],
        "nofly": [[[r[0], r[1]], [r[2], r[1]], [r[2], r[3]], [r[0], r[3]]] for r in
                  [[round(v, 2) for v in rect] for rect in rects]],
        "zones": circles,
        "battery": 40.0,
    }


if __name__ == "__main__":
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "instances")
    os.makedirs(folder, exist_ok=True)
    sizes = [int(a) for a in sys.argv[1:]] or [10, 15, 20, 25]
    for n in sizes:
        instance = generate(n)
        path = os.path.join(folder, f"n{n}.json")
        with open(path, "w") as f:
            json.dump(instance, f, indent=1)
        print("Generated", path, "with", n, "destinations and",
              len(instance["nofly"]), "no-fly zones")
