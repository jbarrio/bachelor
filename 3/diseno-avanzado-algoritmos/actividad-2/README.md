# Actividad 2: planificación multiobjetivo de rutas de drones

Circuito hamiltoniano que sale del hub, visita todos los destinos una vez y vuelve, minimizando a la vez distancia, riesgo sobre zonas sensibles y paradas de recarga, sin cruzar las zonas no-fly.

- Requisitos:

Python 3.9 o superior. Los algoritmos solo usan la librería estándar; matplotlib solo hace falta para las gráficas.

```
% pip install -r requirements.txt
```

- Estructura:

```
common.py                      geometria (interseccion de segmentos), grafo de visibilidad,
                               evaluacion de rutas con recargas, Pareto, hipervolumen y diversidad
generate.py                    genera las instancias .json
exact_bb/exact_bb.py           enfoque 1: branch-and-bound multiobjetivo
geo_heuristic/geo_heuristic.py enfoque 2: envolvente convexa + insercion mas barata
metaheuristic/metaheuristic.py enfoque 3: simulated annealing con 2-opt
experiments.py                 experimento completo, tablas y graficas
tests/test_algorithms.py       juego de pruebas (unittest)
instances/                     dataset: n10, n15, n20 y n25 (destinos), 3 zonas no-fly cada una
results/                       resultados de la ultima ejecucion (csv, png y salida de texto)
```

- Ejecutar todo con un comando:

Ejecuta los tres enfoques sobre todas las instancias de `instances/`, 5 réplicas de cada uno, y deja las tablas y las gráficas en `results/`. Tarda alrededor de un minuto.

```
% make run
```

También acepta instancias concretas:

```
% make run INSTANCES=instances/n10.json
% python3 experiments.py instances/n10.json instances/n15.json
```

Para redibujar solo las gráficas a partir de `results/*.csv`, sin repetir las medidas:

```
% python3 experiments.py --plots
```

- Ejecutar los tests:

Casos hechos a mano para la intersección de segmentos, la dominancia, el hipervolumen, la diversidad y la regla de la batería, y una comprobación de que el branch-and-bound devuelve exactamente la misma frontera que la fuerza bruta (todas las permutaciones) en mapas de 6, 7 y 8 destinos.

```
% make test
```

- Ejecutar cada algoritmo suelto:

Sin argumentos devuelve el usage(). Con una instancia, imprime su frontera de Pareto.

```
% python3 exact_bb/exact_bb.py
Usage: python3 exact_bb/exact_bb.py <instance.json>

% python3 exact_bb/exact_bb.py instances/n10.json
Explored nodes: 250754 (complete, exact front)
| distance km | risk | recharges | route |
|---|---|---|---|
| 61.9 | 11.5 | 1 | 0 2 10 5 8 6 9 4 7 1 3 0 |
| 63.1 | 2.5 | 1 | 0 2 3 10 5 8 6 9 4 7 1 0 |
| 64.7 | 2.1 | 1 | 0 2 3 10 5 8 9 4 7 1 6 0 |
...

% python3 geo_heuristic/geo_heuristic.py instances/n10.json
% python3 metaheuristic/metaheuristic.py instances/n10.json 2027
```

La metaheurística acepta una semilla como segundo argumento (por defecto 2026).

- Generar instancias nuevas:

```
% make instances
% python3 generate.py 10 30
```

- Formato de las instancias .json:

```
name          nombre de la instancia
seed          semilla con la que se ha generado
destinations  numero de destinos (sin contar el hub)
points        coordenadas en km; el 0 es el hub
stations      indices de los destinos que tienen estacion de recarga (el hub tambien recarga)
nofly         zonas no-fly, cada una una lista de vertices
zones         zonas sensibles [x, y, radio] que suman riesgo
battery       capacidad de la bateria, en las mismas unidades que el consumo
```

El consumo de un tramo es su distancia más la mitad de su riesgo. Al pasar por una estación el dron solo recarga si la batería que le queda no le llega hasta la siguiente estación de la ruta.
