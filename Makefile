PYTHON ?= python3
IRL_DIR ?= examples/irl
.DEFAULT_GOAL := help
.PHONY: help install test tests unit-tests coverage format lint examples irl irl-fetch build clean

help: ## Show this help
	@$(PYTHON) -c "import re; f=open('Makefile').read(); [print('  {:<24s} {}'.format(*m.groups())) for m in re.finditer(r'^([a-z_-]+):.*?## (.+)', f, re.M)]"

install: ## Editable install with dev extras
	$(PYTHON) -m pip install -e ".[dev]"

test: tests

tests: ## Pytest with branch coverage (gate 80%)
	PYTHONPATH=. $(PYTHON) -m pytest --cov-branch --cov=pyaudio_square --cov-report=term-missing --cov-report=html tests

unit-tests: tests ## Alias

coverage: tests ## Alias

format: ## Format with ruff
	-$(PYTHON) -m ruff format pyaudio_square tests examples square_reader.py setup.py

lint: format ## Lint with ruff
	-$(PYTHON) -m ruff check pyaudio_square tests examples square_reader.py setup.py

examples: ## Generate synthetic magstripe WAV files in examples/wav/
	PYTHONPATH=. $(PYTHON) examples/make_magstripe_wav.py --outdir examples/wav

irl: ## Decode every WAV in $(IRL_DIR) and report pass/fail
	PYTHONPATH=. $(PYTHON) examples/check_wavs.py $(IRL_DIR)

irl-fetch: ## Fetch public reference WAV samples into $(IRL_DIR)
	PYTHONPATH=. $(PYTHON) examples/fetch_irl_samples.py --outdir $(IRL_DIR)

build: ## Build sdist and wheel into dist/
	$(PYTHON) -m build

clean:
	rm -rf .pytest_cache .coverage htmlcov build dist *.egg-info .ruff_cache
