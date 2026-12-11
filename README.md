# FridgeGraph

**An AI cook with a memory and a conscience.** FridgeGraph tracks the food you have at home and suggests what to cook today. The AI writes the recipes. A [Relate](https://neo4j.com/labs/genai-ecosystem/relate/) knowledge graph, embedded in the app as a single file, gives the AI the right context, checks every answer for allergies and diets, and remembers what you cook.

> Built for the **Relate by Neo4j** hackathon. Judges: everything is on the `relate-hackathon` branch (merged into `main` when it is final). The committed graph store is [`backend/data/kitchen.rl`](backend/data/kitchen.rl).

![FridgeGraph screenshot](docs/screenshot.png)

---

## The problem

- Food goes bad in the fridge because nobody remembers what expires tomorrow.
- "What should I cook?" has a different answer when a friend with a nut allergy comes for dinner.
- Generic AI recipe apps get a flat list of products. They forget that you made borsch two days ago, that you love plov, and that pine nuts can hurt your guest.

## The solution

FridgeGraph keeps your kitchen as a **connected graph**: your products, the ingredients they are, the people you cook for, their allergies and diets, ingredient substitutions, recipes, and your cooking history.

1. **Context.** Before each AI request, the app pulls a small, relevant subgraph: what expires soon, what is low, the allergies and diets of everyone at the table, what you cooked this week, what you rated highly, and which substitutes you have at home.
2. **Validation.** Every AI recipe is checked against the graph before you see it. If there is a path `ingredient -CONTAINS-> allergen <-ALLERGIC_TO- person`, the recipe is repaired (one more AI call that explains the path) or a safe substitute is swapped in, or the recipe is blocked with the reason.
3. **Memory.** When you press **I cooked this**, the used amounts are taken from your inventory, and the meal, its ingredients and your rating go into the graph. Next time the AI knows.
4. **Fallback.** No OpenAI key, or the API is down? Recommendations come from the graph alone (built-in and saved recipes), with the same safety check and the same explanations.

Every recipe card shows a badge like **"Graph-checked: safe for Aigerim and 1 more"** and a **Why?** button with the real graph paths:

```
your Spinach (expires in 1 day) -IS_A-> Spinach <-NEEDS- this recipe
needs Butter (not at home) <-SUBSTITUTE_FOR x0.8- Olive oil <-IS_A- your Olive oil
Pine nuts -CONTAINS-> Tree nuts <-ALLERGIC_TO- Aigerim  =>  replaced with Sunflower seeds
```

---

## How we use Relate and why

### The graph is the context, the check and the memory of the AI

PostgreSQL (or SQLite) stays the source of truth for users, login and product quantities. Relate holds the **knowledge and the memory**:

| Role | What the graph does | Code |
|---|---|---|
| Context | Collects the subgraph around the user and the selected people and turns it into compact facts for the prompt | `build_context`, `context_text` in [`graph/service.py`](backend/inventory/graph/service.py) |
| Validation | Finds allergen paths, diet violations and dislikes; checks what is at home and in what amount; finds safe substitutes | `validate_recipe` |
| Repair | Explains the unsafe path to the AI, or swaps in a `SUBSTITUTE_FOR` ingredient that is itself safe | [`graph/pipeline.py`](backend/inventory/graph/pipeline.py) |
| Memory | `CookEvent`, `RATED`, `SAVED`, `REJECTED` edges; learned name aliases on ingredients | `record_cook`, `upsert_user_recipe` |
| Fallback | Ranks graph recipes by expiring products used, coverage, history and wishes | `offline_recommendations` |

All Cypher lives in one file as named, parameterized constants: [`graph/queries.py`](backend/inventory/graph/queries.py). User input only reaches Relate through `$parameters`.

### Why a graph and not more SQL tables

The questions this app asks are **multi-hop**:

- "Which ingredient of this recipe contains an allergen of someone at the table?" is `Recipe -> Ingredient -> Allergen <- Person <- User`, four hops.
- "I am missing butter; do I have something that can replace it, and is that safe for everyone?" is `Ingredient <- SUBSTITUTE_FOR - Ingredient <- IS_A - Product <- HAS - User`, plus a check of the substitute's own allergen edges.

In SQL these are chains of joins over link tables. In Cypher they are one readable pattern. Even better, the **path itself is the explanation** we show in the UI ("Why?"). The answer and its reason come from the same query.

### Why Relate in single-file mode

- **Portable.** The whole knowledge graph plus the demo user is one file, `backend/data/kitchen.rl` (about 0.4 MB). It is committed to git; judges can open it without running the app.
- **Embedded.** Relate runs inside the Django process. No database server to install, no Docker, no network.
- **Private and offline.** A personal kitchen (allergies, habits) stays on your machine. The offline mode works with no internet at all.
- **Durable.** Every commit goes to Relate's write-ahead log with fsync; `close()` checkpoints into the file.

The store path is set by `RELATE_STORE_PATH` (default `data/kitchen.rl`, relative to `backend/`).

### Concurrency (what we learned about Relate)

Relate allows **one writer per store file** and connections are **thread-affine** (`relate.threadsafety == 1`). Django's dev server is multi-threaded, so [`graph/store.py`](backend/inventory/graph/store.py) owns exactly one connection on one dedicated worker thread; every request submits its Cypher to that thread. Writes are serialized, there is no "storage locked" error inside the app, and the connection is checkpointed and closed at exit. The store opens lazily, so Django's auto-reloader parent process never holds the lock. Management commands (`seed_graph`, `seed_demo`, `sync_graph`) and `scripts/explore_graph.py` need the server stopped.

### Graph model

```mermaid
graph LR
  U[User] -->|HAS| PR[Product<br/>quantity, unit, expiration_date]
  PR -->|IS_A| I[Ingredient<br/>EN name, RU+EN synonyms, category, is_staple]
  U -->|COOKS_FOR| P[Person]
  P -->|ALLERGIC_TO| A[Allergen]
  P -->|FOLLOWS| D[Diet]
  P -->|DISLIKES| I
  R[Recipe<br/>source: seed / ai / user] -->|"NEEDS {amount_g, optional}"| I
  I -->|CONTAINS| A
  I -->|VIOLATES| D
  I -->|"SUBSTITUTE_FOR {ratio, note}"| I
  I -->|PAIRS_WELL_WITH| I
  I -->|IN_CATEGORY| C[Category]
  U -->|COOKED| E[CookEvent<br/>date, stars] -->|OF| R
  U -->|"RATED {stars}"| R
  U -->|SAVED| R
  U -->|REJECTED| R
  U -->|ALWAYS_HAS| I
  R -->|SUITS| M[MealType<br/>breakfast / lunch / dinner]
```

Seed knowledge (`python manage.py seed_graph`, idempotent): 112 ingredients with English and Russian names, the 14 major allergens with `CONTAINS`, 6 diets with `VIOLATES`, 91 `SUBSTITUTE_FOR` edges with ratio and note, 42 `PAIRS_WELL_WITH` edges, and 56 real home recipes with gram amounts (plov, lagman, beshbarmak, manty, baursaks, syrniki, borsch, shchi, olivier, shakshuka, carbonara, chickpea curry, porridges, toasts and more). Every recipe has `(Recipe)-[:SUITS]->(MealType)` edges (19 breakfasts, 34 lunches, 38 dinners; a recipe can suit several meals) and `fridge_life_days`, how long the cooked dish keeps (soup or plov 3-4, dressed salad 1). Users are kept apart: every user query is anchored on `(:User {user_id: $uid})`.

### The flow: Context -> AI -> Validation -> Memory

```mermaid
flowchart LR
  UI["Choose people, time, wish"] --> CTX["Context subgraph<br/>(Relate)"]
  CTX -->|compact facts| AI["OpenAI<br/>structured JSON"]
  AI --> VAL{"Validation<br/>(Relate paths)"}
  VAL -->|safe| SHOW["Recipe card<br/>badge + Why?"]
  VAL -->|allergen path| FIX["AI repair with the path,<br/>or graph substitute"]
  FIX --> VAL
  VAL -->|no safe substitute| BLOCK["Blocked, with reason"]
  CTX -.->|no key / AI error| OFF["Offline: rank graph recipes"] --> VAL
  SHOW -->|I cooked this| MEM["Deduct products (Django)<br/>CookEvent + RATED (Relate)"]
  MEM -.-> CTX
```

### Key Cypher queries

**1. Allergy check: is there a path from this recipe to someone at the table?**

```cypher
MATCH (u:User {user_id: $uid})-[:COOKS_FOR]->(p:Person)-[:ALLERGIC_TO]->(a:Allergen)<-[:CONTAINS]-(i:Ingredient)
WHERE p.pid IN $pids AND i.name IN $names
RETURN i.name AS ingredient, a.name AS allergen, p.pid AS pid, p.name AS person
```

**2. Substitutes I already have at home, for ingredients I do not have**

```cypher
MATCH (u:User {user_id: $uid})-[:HAS]->(p:Product)-[:IS_A]->(alt:Ingredient)-[s:SUBSTITUTE_FOR]->(orig:Ingredient)
WHERE p.status = 'active' AND (p.quantity IS NULL OR p.quantity > 0)
  AND NOT (u)-[:HAS]->(:Product {status: 'active'})-[:IS_A]->(orig)
RETURN orig.name AS original, alt.name AS substitute, p.name AS product, s.ratio AS ratio, s.note AS note
```

**3. Substitute options with their own allergens and diet violations** (Python keeps only the ones that are safe for every selected person)

```cypher
MATCH (alt:Ingredient)-[s:SUBSTITUTE_FOR]->(orig:Ingredient)
WHERE orig.name IN $names
OPTIONAL MATCH (alt)-[:CONTAINS]->(a:Allergen)
WITH alt, s, orig, collect(a.name) AS alt_allergens
OPTIONAL MATCH (alt)-[:VIOLATES]->(d:Diet)
RETURN orig.name AS original, alt.name AS substitute, s.ratio AS ratio, s.note AS note,
       alt_allergens, collect(d.name) AS alt_violates
```

**4. Memory: what did I cook in the last 7 days** (sent to the AI as "do not repeat")

```cypher
MATCH (u:User {user_id: $uid})-[:COOKED]->(e:CookEvent)-[:OF]->(r:Recipe)
WHERE e.date >= $since
RETURN r.rid AS rid, r.title AS title, e.date AS date
ORDER BY date DESC
```

### Name matching: "помидоры черри" -> Tomato

Products have free-text names in any language. [`graph/matching.py`](backend/inventory/graph/matching.py) maps them to `Ingredient` nodes: exact synonym (EN + RU), sub-phrase ("chicken breast fillet"), simple Russian/English stemming, fuzzy match, and, if an OpenAI key is set, an LLM fallback. Learned matches are stored on the ingredient as `aliases`, so the next lookup is instant and the AI is not called twice. The product is linked with `(:Product)-[:IS_A]->(:Ingredient)`. The AI is also asked to tag every recipe ingredient with a `graph_name`; names that still do not match are scanned against allergen keywords as a safety net.

---

## What connects to what

- **Django signals** (`post_save` / `post_delete` on `Product`, after commit) mirror every product into the graph. `python manage.py sync_graph` repairs any drift.
- **"I cooked this"** changes quantities in Django (status `used` at zero) and writes `CookEvent`, `RATED` and the recipe with its `NEEDS` edges to the graph.
- **People** (who you cook for, allergies, diets, dislikes) live only in the graph. Old `diet` / `allergies` profile fields are migrated into the graph automatically.
- **Admin dashboard** (existing feature) shows usage metrics for staff users.

---

## Quick start (one command, no Docker, no OpenAI key needed)

Requirements: Python 3.10+, Node.js 18+.

```bash
git clone https://github.com/heilagg/kitchen_ai_manager.git
cd kitchen_ai_manager
git checkout relate-hackathon   # until it is merged into main
make demo                       # or: ./scripts/demo.sh
```

Then open http://localhost:5173 and log in as **demo / demo12345**.

`make demo` creates `backend/.venv`, installs dependencies (including `relate-db==1.6.0`), creates `backend/.env` with a random secret key, migrates a SQLite database, runs `seed_graph` and `seed_demo` on the committed store, and starts the backend (port 8000) and the frontend (port 5173).

To let the AI write recipes, put your key in `backend/.env` (`OPENAI_API_KEY=sk-...`) and restart. Without a key the app runs in **offline graph mode** and says so on screen.

### What the demo shows

The demo user has 15 products (spinach and milk expire tomorrow, eggs, feta and chicken in 2 days), two people to cook for (**Aigerim**, allergic to tree nuts, and **Timur**, halal), and a cooking history (chicken soup, plov, borsch, an omelette, and a favourite: pasta with basil pesto).

1. Select **Aigerim** and press **Suggest recipes**: the context line shows "Tree nuts: 5 ingredients ruled out by allergies". Cards are graph-checked; **Why?** shows the expiring products each recipe uses.
2. In **My recipes**, press **Cook again** on *Pasta with basil pesto* while Aigerim is selected: the graph replaces pine nuts with your sunflower seeds and basil with your spinach, and shows both paths.
3. Press **I cooked this**: confirm the amounts, rate it, and see the inventory and the graph change.

### Windows (PowerShell)

```powershell
git clone https://github.com/heilagg/kitchen_ai_manager.git
cd kitchen_ai_manager
git checkout relate-hackathon
cd backend
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
Copy-Item .env.example .env   # then set DJANGO_SECRET_KEY to any long random string
$env:DB_ENGINE = "sqlite"
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py seed_graph
.venv\Scripts\python manage.py seed_demo
.venv\Scripts\python manage.py runserver 127.0.0.1:8000
```

In a second terminal:

```powershell
cd kitchen_ai_manager\frontend
npm install
$env:VITE_API_URL = "http://localhost:8000"
npm run dev
```

### Manual setup (macOS / Linux)

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env            # set DJANGO_SECRET_KEY; OPENAI_API_KEY is optional
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_graph
.venv/bin/python manage.py seed_demo
.venv/bin/python manage.py runserver
# second terminal
cd frontend && npm install && npm run dev
```

**Database.** If no `POSTGRES_*` variable is set, Django uses SQLite (`backend/db.sqlite3`). To use PostgreSQL, start it with `docker compose up -d` and set the `POSTGRES_*` variables from `.env.example` (`POSTGRES_PORT=5433` for the compose file). `DB_ENGINE=sqlite|postgres` forces one.

**Your own kitchen.** The committed `kitchen.rl` is the demo store. For daily use, point the app at a private store, for example `RELATE_STORE_PATH=data/personal.rl` in `backend/.env` (ignored by git), then run `python manage.py seed_graph` once and `python manage.py sync_graph` to copy your existing products into it.

---

## Troubleshooting

- **Login fails with "Load failed" (or "Failed to fetch").** The browser cannot reach the backend, almost always for one of two reasons:
  - **Port 5173 was busy** and Vite moved to 5174. The backend only allows `http://localhost:5173` and `http://127.0.0.1:5173` (CORS), so the request is blocked. `scripts/demo.sh` now starts Vite with `--strictPort` and stops with a clear message if 5173 or 8000 is taken. Free the port (`lsof -nP -iTCP:5173 -sTCP:LISTEN`, then `kill <PID>`) or add your port to `CORS_ALLOWED_ORIGINS` in `backend/.env`.
  - **`VITE_API_URL` points somewhere else.** `frontend/.env.local` (not in git) overrides the default `http://localhost:8000` when you run `npm run dev` by hand. `scripts/demo.sh` passes its own `VITE_API_URL` (it wins over `.env` files) and warns when `.env.local` says something different. Check that the URL matches where `runserver` listens.
- **"storage locked" when running `seed_graph`, `seed_demo` or `sync_graph`.** Relate allows one writer per store file: stop the server first.
- **Recipes come "from the graph" only.** There is no `OPENAI_API_KEY` in `backend/.env` (or the API failed); the app runs in offline graph mode on purpose.

## Explore the store without the app

Stop the server first (Relate allows one writer per file), then:

```bash
backend/.venv/bin/python scripts/explore_graph.py
# or one query:
backend/.venv/bin/python scripts/explore_graph.py "MATCH (i:Ingredient)-[:CONTAINS]->(a:Allergen {name:'Gluten'}) RETURN i.name AS name"
```

It opens `backend/data/kitchen.rl` read-only and runs the 8 queries in [`docs/example_queries.cypher`](docs/example_queries.cypher): store contents, who the demo user cooks for, the allergy paths for Aigerim, what expires first, substitutes at home (3 hops), classic recipes that use expiring food and are safe for Aigerim (`EXISTS {}` subquery), cooking memory, and safe substitutes for the pesto.

Plain Python works too:

```python
import relate
conn = relate.connect("backend/data/kitchen.rl", read_only=True)
for row in conn.execute("MATCH (r:Recipe)-[:NEEDS]->(i:Ingredient {name: $n}) RETURN r.title AS title", {"n": "Spinach"}):
    print(row["title"])
conn.close()
```

---

## Architecture

```mermaid
flowchart TB
  subgraph Browser
    FE["React + Vite<br/>EN / RU"]
  end
  subgraph Django["Django + DRF process"]
    API["REST API + JWT"]
    SIG["Product signals"]
    PIPE["graph/pipeline.py<br/>Context -> AI -> Validation"]
    SVC["graph/service.py"]
    ST["graph/store.py<br/>one worker thread, one connection"]
    REL[("Relate embedded<br/>backend/data/kitchen.rl")]
  end
  SQL[("SQLite or PostgreSQL<br/>users, products, quantities")]
  OAI["OpenAI API (optional)"]
  FE --> API
  API --> SQL
  API --> PIPE --> SVC --> ST --> REL
  SIG --> SVC
  PIPE --> OAI
```

| Path | What it is |
|---|---|
| `backend/inventory/graph/store.py` | Relate connection on a single worker thread |
| `backend/inventory/graph/queries.py` | Every Cypher statement, named and parameterized |
| `backend/inventory/graph/knowledge.py` | Seed knowledge: ingredients, allergens, diets, substitutes, pairings, recipes |
| `backend/inventory/graph/service.py` | Context, validation, substitutions, offline ranking, memory, people |
| `backend/inventory/graph/pipeline.py` | The Context -> AI -> Validation -> Repair pipeline |
| `backend/inventory/graph/matching.py` | Free-text name -> Ingredient matcher (EN/RU, fuzzy, LLM) |
| `backend/inventory/graph_views.py` | Graph API endpoints |
| `backend/inventory/ai.py` | OpenAI calls (recipes, repair, shelf-life estimate) |
| `frontend/src/components/CookPanel.jsx` | People picker, time, wish, cards with badge and Why? |

## API

All endpoints need a JWT (`Authorization: Bearer <access>`), except register and login.

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` | Accounts and JWT |
| GET/POST/PUT/DELETE | `/products/` | Inventory (shelf life estimated by AI if no date) |
| GET | `/dashboard/` | Expiring soon, use first |
| POST | `/recipes/generate/` | `{people: [pid], time: "0-20"/"20-40"/"40-60"/"60-120", meal: "breakfast"/"lunch"/"dinner", exclude: [titles already shown], wish, lang}` -> `{mode: ai or offline, context, recipes[4], fewer}`; each recipe has `graph: {status, checked_people, paths, fixes, warnings, used_expiring, missing}` and per-ingredient `availability` and `deduct` |
| POST | `/recipes/scale/` | `{recipe, servings: 1-20, people}` -> the recipe with scaled amounts and fresh "at home / not enough / buy" statuses (no AI call) |
| POST | `/recipes/cook/` | `{recipe, deductions: [{product_id, amount}], stars}`: deduct and remember |
| POST | `/recipes/save/`, `/recipes/unsave/`, `/recipes/reject/`, `/recipes/rate/` | Memory signals |
| GET | `/recipes/mine/` | Saved and cooked recipes |
| POST | `/recipes/repeat/` | `{rid, people}`: re-check a remembered recipe against today's kitchen |
| GET/POST | `/people/`, PUT/DELETE `/people/<pid>/` | People, allergies, diets, dislikes |
| GET | `/graph/vocab/`, `/graph/stats/` | Allergens, diets, ingredients; node counts |
| POST | `/recipes/plan/` | `{people, days, meals: [breakfast, lunch, dinner], mode: daily or batch, exclude, lang}` -> dishes with portions and `plan: {cook_day, covers, servings, keeps_until}`, the day grid and one shopping list. With `{dishes, replace: i}` only dish `i` is swapped |
| POST | `/products/parse/`, `/products/parse-photo/`, `/products/bulk/` | Quick add from one line of text or a photo, then save the edited preview |
| GET/POST | `/shopping/`, DELETE `/shopping/<id>/`, POST `/shopping/<id>/bought/` | Shopping list; "bought" moves an item into the inventory and ticks it |
| POST | `/shopping/add-text/`, `/shopping/add-items/` | Add anything by one line of text ("milk 1 l, 10 eggs"), or a ready list (the plan's) |
| POST | `/shopping/bought-all/`, `/shopping/clear-bought/` | Everything open goes into the inventory and the list is cleared; remove ticked lines |
| POST | `/shopping/from-recipe/` | Add a recipe's missing ingredients |
| GET | `/shopping/unlock/?people=` | Graph query: buy 1-3 items to unlock the most recipes (respects allergies) |
| GET | `/today/` | "Use today": products that expire today or tomorrow and quick recipes for them |

## Tests

```bash
make test
# or: cd backend && DB_ENGINE=sqlite .venv/bin/python manage.py test inventory
```

65 tests. The graph tests use a temporary Relate store and cover: seeding and idempotency, EN/RU name matching, the context subgraph (expiring products, allergies of selected people only), allergen path detection with substitute suggestion, the keyword safety net, substitutes at home with ratios, AI repair with a mocked OpenAI, fallback to graph substitution when the repair fails, offline mode without a key and after an OpenAI error, "I cooked this" deductions and memory, save / not for me, JWT on every endpoint, isolation between users, quick add parsing, the shopping list (free text, bought all, clear bought) and the unlock query, "Use today", time ranges and meal types as hard filters (with the AI retry), "Suggest again" without repeats, servings scaling, and the meal plan: fridge life is never exceeded, no product is used after it expires, two dishes never take more than there is, a new plan never repeats dishes, replacing one dish.

## Daily use features

- **Quick add**: type "2 kg potatoes, milk, 6 eggs" in one line (AI, or simple rules without a key) or take a photo of a receipt or the fridge (needs an OpenAI key). You always edit a preview before saving.
- **Shopping list**: add anything in one line ("milk 1 l, 10 eggs", same parser as quick add), missing ingredients from any recipe, or **Add to shopping list** next to any product in the inventory (highlighted when it runs low). Tick an item as bought and it goes into the inventory with an estimated shelf life; **Bought all** moves everything at once (after a confirmation on the page), **Clear bought** removes ticked lines. **Buy to unlock** is a graph query: which 1-3 items open the most recipes, never with an allergen of the selected people.
- **Recipe suggestions**: exactly 4 (3 AI ideas + 1 classic from the graph that passes every filter, or 4 AI ideas). Time is a range (up to 20, 20-40, 40-60 minutes, 1-2 hours), sent to the AI as a hard rule and checked strictly: recipes outside the range are dropped, the AI gets one retry with the reason, then the graph fills the gap with the same range. **Meal** (breakfast, lunch, dinner) is a graph tag (`SUITS -> MealType`). **Suggest again** gives 4 new recipes with the same filters and never repeats a dish (or a near-copy) shown in the series.
- **Servings**: a "- 2 +" stepper (1-20) in every recipe card and in cooking mode. Default is the number of people at the table (or the plan's portions). Amounts are rescaled instantly with friendly rounding (whole eggs with "≈", grams to 5 g); then the backend re-checks what is at home, without an AI call. "I cooked this" and "Missing to shopping list" use the chosen servings.
- **Use today**: products that expire today or tomorrow, with quick recipes for them. `python manage.py daily_summary` prints the same summary for every user (run it from cron for a morning reminder; no external services).
- **3-day plan**: choose the meals (breakfast, lunch, dinner) and the mode. **I cook every day**: one dish per meal per day. **I cook for several days** (batch cooking): one cooking covers several meals ("cook on Day 1, eat: Day 1 dinner, Day 2 lunch, Day 3 dinner") with portions = people x meals, and a dish is never planned later than the day it was cooked + how long it keeps in the fridge. The planner simulates the stock day by day: a product is never used after it expires, the soonest-expiring food goes into the first days, two dishes never take more than there is (the rest goes to one combined shopping list). Same graph check for allergies, diets and dislikes. **Replace this dish** and **New plan** (no repeats).
- **Cooking mode**: one step at a time, big text, timers found in the steps ("10 min"), and the screen stays on (Wake Lock).
- **PWA**: on a phone, "Add to Home Screen" installs FridgeGraph like an app (manifest + service worker in the production build).

## Use it on your phone (home network)

Run the backend and the frontend on your computer and open them from a phone on the same Wi-Fi. Find the computer's IP (macOS: `ipconfig getifaddr en0`, Windows: `ipconfig`), for example `192.168.1.20`.

```bash
# backend/.env
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,192.168.1.20
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://192.168.1.20:5173
```

```bash
cd backend && .venv/bin/python manage.py runserver 0.0.0.0:8000
```

```bash
cd frontend && VITE_API_URL=http://192.168.1.20:8000 npm run dev -- --host 0.0.0.0
```

Open `http://192.168.1.20:5173` on the phone. The Wake Lock API and the service worker need HTTPS (or localhost), so on plain HTTP the screen may still turn off in cooking mode; everything else works.

## Deploy notes (not deployed)

- One small VM or container is enough: Django with gunicorn, the built frontend (`npm run build`, the `dist/` folder) served by nginx or Caddy with HTTPS (needed for the PWA and Wake Lock).
- Relate is embedded and opens its store file for writing in **one process only**. Run gunicorn with **one worker** and several threads (`gunicorn smart_food.wsgi -w 1 --threads 8`); every graph call already goes through one worker thread. Keep `RELATE_STORE_PATH` on a persistent disk and back it up together with the database.
- Use PostgreSQL (`POSTGRES_*` variables), `DJANGO_DEBUG=False`, a real `DJANGO_SECRET_KEY`, and set `DJANGO_ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS` to your domain.
- Stop the server before running `seed_graph` or `sync_graph`: they need the store for writing.

## Roadmap

- Push notifications for "Use today" (the `daily_summary` command is the base).
- Vector search over recipes with Relate's vector index.
