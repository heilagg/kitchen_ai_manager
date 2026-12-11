.PHONY: demo test seed explore build

demo:  ## Run the full demo (SQLite + committed Relate store), no Docker, no OpenAI key needed
	./scripts/demo.sh

test:  ## Run the backend tests (uses a temporary Relate store)
	cd backend && DB_ENGINE=sqlite .venv/bin/python manage.py test inventory

seed:  ## Rebuild the knowledge + demo data in backend/data/kitchen.rl (stop the server first)
	cd backend && DB_ENGINE=sqlite RELATE_STORE_PATH=data/kitchen.rl .venv/bin/python manage.py seed_graph
	cd backend && DB_ENGINE=sqlite RELATE_STORE_PATH=data/kitchen.rl .venv/bin/python manage.py seed_demo

explore:  ## Print what is inside the committed store (no app needed)
	backend/.venv/bin/python scripts/explore_graph.py

build:
	cd frontend && npm run build
