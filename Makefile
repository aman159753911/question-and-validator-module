.PHONY: install lint format format-check typecheck test coverage examples cli build check clean

PYTHON ?= python

install:
	$(PYTHON) -m pip install -e ".[dev]"

lint:
	ruff check .

format:
	ruff format .

format-check:
	ruff format --check .

typecheck:
	mypy

test:
	pytest -m "not live"

coverage:
	pytest -m "not live" --cov=question_validator --cov-report=term-missing --cov-report=html

examples:
	$(PYTHON) examples.py

cli:
	question-validator --provider mock --no-interactive

build:
	$(PYTHON) -m build
	twine check dist/*

check: lint format-check typecheck test

clean:
	rm -rf build dist .coverage coverage.xml htmlcov .pytest_cache .ruff_cache .mypy_cache
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
