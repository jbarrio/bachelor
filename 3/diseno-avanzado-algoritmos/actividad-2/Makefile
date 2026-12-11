PYTHON ?= python3

.PHONY: run test instances

# make run                          -> todas las instancias de instances/
# make run INSTANCES=mi_mapa.json   -> solo las instancias indicadas
run:
	$(PYTHON) experiments.py $(INSTANCES)

instances:
	$(PYTHON) generate.py

test:
	$(PYTHON) -m unittest discover -s tests -v
