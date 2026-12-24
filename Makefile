PYTHON ?= python3
IRL_DIR ?= tests/irl_corpus
.DEFAULT_GOAL := help
.PHONY: help install test tests unit-tests coverage format lint fixtures irl build clean

help: ## Show this help
	@$(PYTHON) -c "import re; f=open('Makefile').read(); [print('  {:<24s} {}'.format(*m.groups())) for m in re.finditer(r'^([a-z_-]+):.*?## (.+)', f, re.M)]"

install: ## Editable install with dev extras
	$(PYTHON) -m pip install -e ".[dev]"

test: tests

tests: ## Run pytest with coverage (IRL corpus auto-fetched and cleaned)
	PYTHONPATH=. $(PYTHON) -m pytest --cov-branch --cov=pyaudio_square --cov-report=term-missing --cov-report=html tests

unit-tests: tests ## Alias

coverage: tests ## Alias

format: ## Format with ruff
	-$(PYTHON) -m ruff format pyaudio_square tests setup.py

lint: format ## Lint with ruff
	-$(PYTHON) -m ruff check pyaudio_square tests setup.py

fixtures: ## Generate synthetic magstripe WAV fixtures in tests/fixtures/wav/
	PYTHONPATH=. $(PYTHON) -m tests.support --outdir tests/fixtures/wav

irl: ## Run IRL corpus tests (public corpus auto-fetched and cleaned)
	PYTHONPATH=. $(PYTHON) -m pytest tests/test_irl_samples.py

build: ## Build sdist and wheel into dist/
	$(PYTHON) -m build

clean:
	rm -rf .pytest_cache .coverage htmlcov build dist *.egg-info .ruff_cache tests/irl_corpus/*.wav tests/irl_corpus/SOURCES.txt
