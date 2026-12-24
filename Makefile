PYTHON ?= python3
IRL_DIR ?= tests/irl_corpus
.DEFAULT_GOAL := help
.PHONY: help install test tests unit-tests coverage format lint fixtures irl irl-fetch build clean

help: ## Show this help
	@$(PYTHON) -c "import re; f=open('Makefile').read(); [print('  {:<24s} {}'.format(*m.groups())) for m in re.finditer(r'^([a-z_-]+):.*?## (.+)', f, re.M)]"

install: ## Editable install with dev extras
	$(PYTHON) -m pip install -e ".[dev]"

test: tests

tests: ## Fetch IRL corpus, run pytest + coverage, then remove the corpus
	@set -e; \
	cleanup() { PYTHONPATH=. $(PYTHON) tests/tools/fetch_irl_samples.py --clean --outdir "$(IRL_DIR)" >/dev/null 2>&1 || true; }; \
	trap cleanup EXIT INT TERM; \
	PYTHONPATH=. $(PYTHON) tests/tools/fetch_irl_samples.py --outdir "$(IRL_DIR)"; \
	PYTHONPATH=. PYAUDIO_SQUARE_IRL_DIR="$(IRL_DIR)" $(PYTHON) -m pytest --cov-branch --cov=pyaudio_square --cov-report=term-missing --cov-report=html tests

unit-tests: tests ## Alias

coverage: tests ## Alias

format: ## Format with ruff
	-$(PYTHON) -m ruff format pyaudio_square tests setup.py

lint: format ## Lint with ruff
	-$(PYTHON) -m ruff check pyaudio_square tests setup.py

fixtures: ## Generate synthetic magstripe WAV fixtures in tests/fixtures/wav/
	PYTHONPATH=. $(PYTHON) tests/tools/make_magstripe_wav.py --outdir tests/fixtures/wav

irl: ## Decode every WAV in $(IRL_DIR) and report pass/fail
	PYTHONPATH=. $(PYTHON) tests/tools/check_wavs.py $(IRL_DIR)

irl-fetch: ## Fetch public reference WAV samples into $(IRL_DIR)
	PYTHONPATH=. $(PYTHON) tests/tools/fetch_irl_samples.py --outdir $(IRL_DIR)

build: ## Build sdist and wheel into dist/
	$(PYTHON) -m build

clean:
	rm -rf .pytest_cache .coverage htmlcov build dist *.egg-info .ruff_cache tests/irl_corpus/*.wav tests/irl_corpus/SOURCES.txt
