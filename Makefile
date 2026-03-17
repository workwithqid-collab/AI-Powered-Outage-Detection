.PHONY: help install dev test clean docker docker-up docker-down logs init

help:
	@echo "AI-Powered Outage Prediction System - Makefile"
	@echo ""
	@echo "Available commands:"
	@echo "  make install       - Install Python dependencies"
	@echo "  make venv          - Create virtual environment"
	@echo "  make dev           - Run in development mode"
	@echo "  make test          - Run test suite"	@echo "  make test-api-keys - Test API key connections"	@echo "  make docker        - Build Docker image"
	@echo "  make docker-up     - Start Docker containers"
	@echo "  make docker-down   - Stop Docker containers"
	@echo "  make logs          - View application logs"
	@echo "  make init          - Initialize database"
	@echo "  make clean         - Clean up temporary files"

venv:
	python -m venv venv
	@echo "Virtual environment created. Activate with: venv\\Scripts\\activate"

install:
	pip install -r requirements.txt

dev: install
	python main.py

test-api-keys:
	python test_api_keys.py

docker:
	docker build -t outage-prediction:latest .

docker-up:
	docker-compose up -d
	@echo "Application started at http://localhost:8000"

docker-down:
	docker-compose down

docker-logs:
	docker-compose logs -f app

logs:
	tail -f logs/app.log

init: install
	python -c "from src.database.database import create_all_tables; create_all_tables()"
	@echo "Database initialized successfully"

sync-monitors:
	curl -X POST http://localhost:8000/api/monitors/sync

predict-all:
	curl -X POST http://localhost:8000/api/predictions/predict-all

generate-report:
	curl -X POST http://localhost:8000/api/reports/generate-daily

health:
	curl http://localhost:8000/health

status:
	curl http://localhost:8000/api/status

docs:
	@echo "API documentation available at:"
	@echo "http://localhost:8000/docs"

clean:
	find . -type d -name __pycache__ -exec rm -r {} + 2>/dev/null
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name ".coverage" -delete
	find . -type d -name ".pytest_cache" -exec rm -r {} + 2>/dev/null
	find . -type d -name ".mypy_cache" -exec rm -r {} + 2>/dev/null
	find . -type d -name "htmlcov" -exec rm -r {} + 2>/dev/null

lint:
	pylint src/ --disable=all --enable=E,F

format:
	black src/ tests/ main.py

requirements:
	pip freeze > requirements.txt

production-install:
	pip install -r requirements.txt --no-dev

.DEFAULT_GOAL := help
