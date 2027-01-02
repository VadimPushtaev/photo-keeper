.PHONY: pre-commit install check lint typecheck format test build deploy

install:
	poetry install

pre-commit: check

check: lint typecheck test
	poetry check --lock

lint:
	poetry run ruff check .
	poetry run ruff format --check .

typecheck:
	poetry run mypy

format:
	poetry run ruff format .

test:
	lake build LayoutChecks
	lake test
	poetry run python build.py
	poetry run pytest --cov=photo_keeper --cov-branch --cov-report=term-missing --cov-fail-under=95

build:
	poetry build

deploy:
	poetry run python scripts/deploy.py
