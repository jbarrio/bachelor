#!/usr/bin/env python3
# Juego de pruebas: casos hechos a mano para la geometria, la dominancia, las
# medidas de la frontera y la regla de la bateria, y una comprobacion de que el
# branch-and-bound da la misma frontera que la fuerza bruta en mapas pequenos.
# Uso: make test   (o python3 -m unittest discover -s tests -v)

import itertools
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
for folder in ["", "exact_bb", "geo_heuristic", "metaheuristic"]:
    sys.path.insert(0, os.path.join(ROOT, folder))
import common
import exact_bb
import generate
import geo_heuristic
import metaheuristic

SQUARE = [[2, 2], [4, 2], [4, 4], [2, 4]]


class Geometry(unittest.TestCase):
    def test_segments_cross(self):
        self.assertTrue(common.segments_intersect((0, 0), (2, 2), (0, 2), (2, 0)))

    def test_parallel_segments_do_not_cross(self):
        self.assertFalse(common.segments_intersect((0, 0), (2, 0), (0, 1), (2, 1)))

    def test_touching_at_an_end_is_not_a_cross(self):
        self.assertFalse(common.segments_intersect((0, 0), (1, 1), (1, 1), (2, 0)))

    def test_point_in_polygon(self):
        self.assertTrue(common.point_in_polygon((3, 3), SQUARE))
        self.assertFalse(common.point_in_polygon((5, 3), SQUARE))

    def test_visible(self):
        self.assertFalse(common.visible((0, 3), (6, 3), [SQUARE]))  # atraviesa la zona
        self.assertTrue(common.visible((0, 0), (6, 0), [SQUARE]))    # pasa por debajo
        # de esquina a esquina por dentro: no corta ningun lado, lo pilla el
        # punto medio
        self.assertFalse(common.visible((2, 2), (4, 4), [SQUARE]))


class Pareto(unittest.TestCase):
    def test_dominates(self):
        self.assertTrue(common.dominates((1, 2, 3), (1, 2, 4)))
        self.assertFalse(common.dominates((1, 2, 3), (1, 2, 3)))     # igual no domina
        self.assertFalse(common.dominates((1, 5, 3), (2, 2, 3)))     # compromiso

    def test_pareto_add(self):
        front = common.pareto_add([], (2, 2, 1), [0, 1])
        front = common.pareto_add(front, (3, 3, 1), [0, 2])  # dominado: no entra
        self.assertEqual([f for f, _ in front], [(2, 2, 1)])
        front = common.pareto_add(front, (1, 1, 1), [0, 3])  # domina: echa al otro
        self.assertEqual([f for f, _ in front], [(1, 1, 1)])

    def test_hypervolume(self):
        # un punto en el ideal domina todo el cuadrado hasta (1,1; 1,1)
        self.assertAlmostEqual(common.hypervolume([(0, 0)]), 1.21)
        # (0,1): 1,1 * 0,1 = 0,11 y (1,0): 0,1 * 1 = 0,10
        self.assertAlmostEqual(common.hypervolume([(0, 1), (1, 0)]), 0.21)

    def test_diversity(self):
        self.assertAlmostEqual(common.diversity([(0, 0), (3, 4)]), 5.0)
        self.assertEqual(common.diversity([(0, 0)]), 0.0)


class Battery(unittest.TestCase):
    # triangulo hub -> 1 -> 2 -> hub con tramos de 4 y sin riesgo
    M = {"dist": [[0, 4, 4], [4, 0, 4], [4, 4, 0]],
         "risk": [[0, 0, 0], [0, 0, 0], [0, 0, 0]],
         "cons": [[0, 4, 4], [4, 0, 4], [4, 4, 0]]}

    def test_recharges_only_when_needed(self):
        # en 1 le quedan 6 y hasta el hub necesita 8: recarga una vez
        instance = {"battery": 10, "stations": [1]}
        self.assertEqual(common.evaluate([0, 1, 2], instance, self.M), (12, 0, 1))

    def test_no_station_no_route(self):
        instance = {"battery": 10, "stations": []}
        self.assertIsNone(common.evaluate([0, 1, 2], instance, self.M))

    def test_check_route(self):
        common.check_route([0, 2, 1], 3)
        with self.assertRaises(AssertionError):
            common.check_route([1, 0, 2], 3)


def brute_force(instance, m):
    front = []
    n = len(instance["points"])
    for perm in itertools.permutations(range(1, n)):
        route = [0] + list(perm)
        result = common.evaluate(route, instance, m)
        if result is not None:
            front = common.pareto_add(front, result, route)
    return sorted(f for f, _ in front)


class Algorithms(unittest.TestCase):
    # mapas pequenos con semillas elegidas para que la frontera tenga bastantes puntos
    CASES = [(6, 9), (7, 18), (8, 22)]   # (destinos, semilla) -> 10, 11 y 15 rutas

    def test_bb_matches_brute_force(self):
        for n, seed in self.CASES:
            with self.subTest(n=n):
                instance = generate.generate(n, seed=seed)
                m = common.build_matrices(instance)
                front, _, cut = exact_bb.exact_bb(instance, m)
                self.assertFalse(cut)
                self.assertEqual(sorted(f for f, _ in front),
                                 brute_force(instance, m))

    def test_heuristics_never_beat_the_exact_front(self):
        instance = generate.generate(8, seed=22)
        m = common.build_matrices(instance)
        exact = brute_force(instance, m)
        self.assertEqual(len(exact), 15)
        for front in (geo_heuristic.geo_heuristic(instance, m),
                      metaheuristic.metaheuristic(instance, m)):
            for f, route in front:
                common.check_route(route, len(instance["points"]))
                self.assertFalse(any(common.dominates(f, e) for e in exact))


if __name__ == "__main__":
    unittest.main()
