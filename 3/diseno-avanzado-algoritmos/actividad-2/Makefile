PYTHON ?= python3

# make run                          -> todas las instancias de instances/
# make run INSTANCES=mi_mapa.json   -> solo las instancias indicadas
run:
	$(PYTHON) experiments.py $(INSTANCES)

instances:
	$(PYTHON) generate.py
