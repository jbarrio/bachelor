#!/usr/bin/env python3
# Experimento completo: ejecuta los tres enfoques sobre las instancias .json,
# mide tiempo (media de 5 replicas) y memoria pico (en una pasada aparte, para
# que tracemalloc no infle los tiempos), calcula hipervolumen y diversidad de
# cada frontera, comprueba las rutas con asserts y guarda tablas y graficas en
# results/.
# Uso: python3 experiments.py [instancia.json ...]   (sin argumentos: instances/*.json)

import csv
import glob
import os
import statistics
import sys
import time
import tracemalloc

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
for folder in ["exact_bb", "geo_heuristic", "metaheuristic"]:
    sys.path.insert(0, os.path.join(HERE, folder))
import common
import exact_bb
import geo_heuristic
import metaheuristic

REPLICAS = 5
SEED = 2026
ALGORITHMS = ["BB", "GEO", "META"]


def run(name, instance, m, replica):
    if name == "BB":
        front, nodes, cut = exact_bb.exact_bb(instance, m)
        return front, {"nodes": nodes, "cut": cut}
    if name == "GEO":
        return geo_heuristic.geo_heuristic(instance, m), {}
    return metaheuristic.metaheuristic(instance, m, SEED + replica), {}


def measure(name, instance, m):
    """Tiempo de CPU de REPLICAS ejecuciones y memoria pico en una pasada aparte.

    La memoria se mide con tracemalloc en otra ejecucion para que su coste no
    infle los tiempos. Devuelve (fronteras, tiempos, KiB pico, info del BB).
    """
    fronts = []
    times = []
    info = {}
    for replica in range(REPLICAS):
        start = time.process_time()
        front, info = run(name, instance, m, replica)
        times.append(time.process_time() - start)
        fronts.append(front)

    tracemalloc.start()
    run(name, instance, m, 0)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()

    return fronts, times, peak / 1024, info


def check(front, instance, m):
    """Asserts: rutas hamiltonianas, objetivos recalculados iguales y sin dominados."""
    n = len(instance["points"])
    for objectives, route in front:
        common.check_route(route, n)
        assert common.evaluate(route, instance, m) == objectives, "battery or objectives do not match"
    for a, _ in front:
        for b, _ in front:
            assert not common.dominates(a, b), "front has dominated points"


if __name__ == "__main__":
    paths = sys.argv[1:] or glob.glob(os.path.join(HERE, "instances", "*.json"))
    instances = sorted((common.load_instance(p) for p in paths), key=lambda i: i["destinations"])
    out = os.path.join(HERE, "results")
    os.makedirs(out, exist_ok=True)

    rows = []
    front_rows = []
    for instance in instances:
        start = time.process_time()
        m = common.build_matrices(instance)
        prep = (time.process_time() - start) * 1000

        results = {}
        for name in ALGORITHMS:
            fronts, times, peak, info = measure(name, instance, m)
            for front in fronts:
                check(front, instance, m)
            results[name] = (fronts, times, peak, info)

        # si el BB ha terminado su frontera es exacta: nadie puede dominarla
        fronts, _, _, info = results["BB"]
        if not info["cut"]:
            for name in ["GEO", "META"]:
                for front in results[name][0]:
                    for a, _ in front:
                        for b, _ in fronts[0]:
                            assert not common.dominates(a, b), "exact front dominated by " + name

        # normalizo distancia y riesgo con el mejor y el peor valor de todas las fronteras
        every = [o for name in ALGORITHMS for front in results[name][0] for o, _ in front]
        ideal = (min(o[0] for o in every), min(o[1] for o in every))
        nadir = (max(o[0] for o in every), max(o[1] for o in every))

        for name in ALGORITHMS:
            fronts, times, peak, info = results[name]
            hvs = []
            divs = []
            for replica, front in enumerate(fronts):
                points = common.normalize([(o[0], o[1]) for o, _ in front], ideal, nadir)
                hvs.append(common.hypervolume(points))
                divs.append(common.diversity(points))
                for (d, r, c), route in sorted(front):
                    front_rows.append([instance["name"], name, replica + 1, d, r, c,
                                       " ".join(map(str, route + [0]))])
            rows.append({
                "instance": instance["name"],
                "destinations": instance["destinations"],
                "algorithm": name,
                "time_ms": statistics.mean(times) * 1000,
                "time_sd_ms": statistics.stdev(times) * 1000,
                "peak_kib": peak,
                "front_size": statistics.mean(len(f) for f in fronts),
                "hv": statistics.mean(hvs),
                "hv_sd": statistics.stdev(hvs),
                "diversity": statistics.mean(divs),
                "best_distance": min(o[0] for f in fronts for o, _ in f),
                "best_risk": min(o[1] for f in fronts for o, _ in f),
                "min_recharges": min(o[2] for f in fronts for o, _ in f),
                "bb_nodes": info.get("nodes", ""),
                "bb_cut": info.get("cut", ""),
                "prep_ms": prep,
            })

    print("| instance | algorithm | time ms (sd) | peak KiB | front | HV (sd) | diversity | best km | best risk | min recharges |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['instance']} | {r['algorithm']} | {r['time_ms']:.1f} ({r['time_sd_ms']:.1f}) | {r['peak_kib']:.1f} | "
              f"{r['front_size']:.1f} | {r['hv']:.3f} ({r['hv_sd']:.3f}) | {r['diversity']:.3f} | "
              f"{r['best_distance']:.1f} | {r['best_risk']:.2f} | {r['min_recharges']} |")
    print()
    print("| instance | visibility graph ms | BB nodes | BB cut |")
    print("|---|---|---|---|")
    for r in rows:
        if r["algorithm"] == "BB":
            print(f"| {r['instance']} | {r['prep_ms']:.1f} | {r['bb_nodes']} | {r['bb_cut']} |")

    with open(os.path.join(out, "results.csv"), "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    with open(os.path.join(out, "fronts.csv"), "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["instance", "algorithm", "replica", "distance", "risk", "recharges", "route"])
        writer.writerows(front_rows)

    # ---------------------------------------------------------------- graficas
    # en blanco y negro, como las de la actividad 1
    plt.rcParams["font.size"] = 9
    sizes = [i["destinations"] for i in instances]
    lines = {"BB": "o-", "GEO": "s--", "META": "^:"}
    colors = {"BB": "black", "GEO": "gray", "META": "white"}

    plt.figure(figsize=(4.6, 2.4))
    for name in ALGORITHMS:
        plt.plot(sizes, [r["time_ms"] for r in rows if r["algorithm"] == name], lines[name], color="black", label=name)
    plt.yscale("log")
    plt.xlabel("N (destinations)")
    plt.ylabel("mean time (ms)")
    plt.xticks(sizes)
    plt.grid(True, linewidth=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(out, "time_vs_n.png"))

    for key, label, filename in [("hv", "hypervolume", "hypervolume.png"),
                                 ("diversity", "diversity", "diversity.png")]:
        plt.figure(figsize=(4.6, 2.4))
        width = 0.25
        for k, name in enumerate(ALGORITHMS):
            values = [r[key] for r in rows if r["algorithm"] == name]
            plt.bar([x + (k - 1) * width for x in range(len(sizes))], values, width,
                    color=colors[name], edgecolor="black", label=name)
        plt.xticks(range(len(sizes)), [f"N={s}" for s in sizes])
        plt.ylabel(label)
        plt.ylim(0, max(r[key] for r in rows) * 1.25)
        plt.grid(True, linewidth=0.3)
        plt.legend(ncol=3, loc="upper left")
        plt.tight_layout()
        plt.savefig(os.path.join(out, filename))

    fig, axes = plt.subplots(2, 2, figsize=(6.5, 5))
    for ax, instance in zip(axes.flat, instances):
        for name in ALGORITHMS:
            points = [(float(r[3]), float(r[4])) for r in front_rows
                      if r[0] == instance["name"] and r[1] == name and r[2] == 1]
            ax.plot([p[0] for p in points], [p[1] for p in points], lines[name][0],
                    color=colors[name], markeredgecolor="black", label=name)
        ax.set_title(f"N={instance['destinations']}")
        ax.set_xlabel("distance (km)")
        ax.set_ylabel("risk")
        ax.grid(True, linewidth=0.3)
    axes.flat[0].legend()
    fig.tight_layout()
    fig.savefig(os.path.join(out, "fronts.png"))

    print()
    print("All asserts passed. Tables and plots saved in results/")
