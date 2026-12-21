# brasilciv: atalhos do pipeline de dados (ver pipeline_br/README.md)
PY ?= python3

.PHONY: install fetch fetch-official build warehouse check test all serve clean

install:
	$(PY) -m pip install -r requirements-br.txt

fetch:          ## baixa as fontes para raw/ (cache por sha256)
	$(PY) -m pipeline_br fetch

fetch-official: ## tenta antes as APIs oficiais, na edição mais recente
	$(PY) -m pipeline_br fetch --official

build:          ## raw/ → web/data/
	$(PY) -m pipeline_br build

warehouse:      ## DuckDB + marts em Parquet
	$(PY) -m pipeline_br warehouse

check:          ## qualidade dos dados (sai com 1 em FAIL)
	$(PY) -m pipeline_br check

test:
	$(PY) -m pytest -q tests_br

all:
	$(PY) -m pipeline_br all && $(PY) -m pytest -q tests_br

serve:          ## site em http://127.0.0.1:8765
	cd web && $(PY) -m http.server 8765

clean:
	rm -rf data/warehouse data/marts pipeline_br/_cache
