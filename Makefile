PY := .venv/bin/python
PIP := .venv/bin/pip

.PHONY: setup download acs trends access indices maps optimize validate all clean

setup:
	python3 -m venv .venv
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt

download:
	$(PY) pipeline/01_download.py

acs:
	$(PY) pipeline/02_acs_build.py

trends:
	$(PY) pipeline/03_trends.py

access:
	$(PY) pipeline/04_access.py

development:
	$(PY) pipeline/08_development.py

indices:
	$(PY) pipeline/05_indices.py

maps:
	$(PY) pipeline/06_maps.py

optimize:
	$(PY) pipeline/07_optimize.py

validate:
	$(PY) pipeline/99_validate.py

all: download acs trends access development indices maps validate

clean:
	rm -rf data/raw/* outputs/maps/* outputs/tables/*
	touch data/raw/.gitkeep
