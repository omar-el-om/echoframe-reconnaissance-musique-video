.PHONY: help up down demo native test lint evaluate

help:            ## Affiche cette aide
	@grep -E '^[a-z]+: .*##' $(MAKEFILE_LIST) | sed 's/:.*##/ :/'

up:              ## Lance l'application avec Docker
	docker compose up --build -d

down:            ## Arrête l'application
	docker compose down

demo:            ## Crée et ajoute le catalogue de démonstration
	docker compose run --rm demo

native:          ## Compile la bibliothèque C++
	g++ -O3 -std=c++17 -Wall -Wextra -Werror -shared -fPIC -o backend/native/libvoting.so backend/native/voting.cpp

test: native     ## Lance tous les tests (PostgreSQL et Redis requis)
	cd backend && python -m pytest --cov=app

lint:            ## Vérifie le style du code
	ruff check --config backend/pyproject.toml backend scripts
	ruff format --check --config backend/pyproject.toml backend scripts

evaluate:        ## Mesure la précision sur le catalogue de démonstration
	python scripts/evaluate.py data/demo --trials 40 --report docs/resultats-demo.md
