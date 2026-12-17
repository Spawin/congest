.PHONY: up down reset logs test lint

up:      ## Construit et lance toute l'application sur http://localhost:8080
	docker compose up --build

down:    ## Arrête les conteneurs
	docker compose down

reset:   ## Arrête et supprime la base (données de démonstration recréées au prochain up)
	docker compose down -v

logs:
	docker compose logs -f backend

test:    ## Lance la suite de tests du backend contre PostgreSQL (démarre la base si besoin)
	docker compose run --rm --entrypoint "" backend pytest

lint:
	docker compose run --rm --no-deps --entrypoint "" backend sh -c "ruff check . && ruff format --check ."
