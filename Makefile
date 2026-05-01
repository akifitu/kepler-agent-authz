.PHONY: install bootstrap up down test demo-low demo-high clean reset-audit fmt lint

install:
	pip install -e ".[dev]"

bootstrap:
	python -m scripts.bootstrap

up:
	bash scripts/run-all-dev.sh

down:
	pkill -f "uvicorn services" || true

test:
	pytest -v

demo-low:
	bash scripts/demo-low-risk.sh

demo-high:
	bash scripts/demo-high-risk.sh

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	rm -rf .pytest_cache .ruff_cache .mypy_cache
	rm -f data/*.sqlite3 data/keys/*.pem

reset-audit:
	rm -f audit/storage/*.jsonl

fmt:
	ruff format .

lint:
	ruff check .
