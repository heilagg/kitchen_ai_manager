# Hackathon plan: Relate by Neo4j (deadline 2026-12-11 18:00 PST)

Branch: `relate-hackathon`. A new Claude Code session should continue from the first unchecked phase.

## Phases (Part A)

- [x] 1. Prep: `.gitignore`, "Sync local changes" commit on `main`, branch, Relate API study
- [x] 2. Graph layer (`backend/inventory/graph/`), model, `seed_graph`, product sync (signals + `sync_graph`)
- [x] 3. Backend: context subgraph, validation, offline fallback, tests
- [x] 4. Frontend: people picker, wishes, badges, "Why?" paths
- [x] 5. "I cooked this", save / not for me / rating, people and allergies
- [x] 6. `seed_demo`, store committed, explore script, SQLite fallback, one-command demo, clean-clone check
- [x] 7. README, DEVPOST.md, VIDEO_SCRIPT.md, SUBMIT_CHECKLIST.md

Part B starts only after Part A is committed and pushed.

### Part A status (2026-12-11)

Done and verified: tests (39) pass on SQLite and Postgres, `npm run build` passes, clean clone + `scripts/demo.sh` works,
browser check of: AI recipes with graph context, badges, Why? paths, Cook again with allergy fix, I cooked this (deductions + memory), EN/RU.
`relate-hackathon` merged into `main` after Part A so judges see the final version on the default branch; Part B continues on the branch.

## Part B (personal use)

- [x] B1 Quick add from one line of text
- [x] B2 Add by photo (OpenAI vision)
- [x] B3 Shopping list + "buy 1-3 items to unlock the most recipes"
- [x] B4 Mobile layout, PWA, cooking mode with timers, Wake Lock
- [x] B5 "Use today" morning block
- [x] B6 3-day planner
- [x] B7 Home-network / deploy notes

Part B decisions:
- Part B stays on `relate-hackathon` until the judging is over; `main` keeps the Part A version that was submitted. Merge after the deadline.
- Quick add works without a key (rule parser); photo needs a key. Every parse ends in an editable preview, nothing is saved blindly.
- "Buy to unlock" is a greedy graph query over recipes missing at most 2 non-staple ingredients, skipping allergens of the selected people.
- The planner reuses the generate pipeline (same validation) with a plan wish, then orders days by the soonest-expiring product used.
- Notifications without external services: `manage.py daily_summary` (run from cron) prints the "Use today" summary for each user.
- CORS origins are now read from `CORS_ALLOWED_ORIGINS` so a phone on the LAN can be allowed.
- Wake Lock and the service worker need HTTPS or localhost; on plain HTTP from a phone they are skipped silently.

## Part C (daily use, round 2) — 2026-12-11, branch `relate-hackathon` only (main stays as judged until 2026-12-12 07:00 Almaty)

- [x] C1 Shopping list: add anything by free text, "Add to shopping list" in the inventory, "Bought all" with an on-page confirm, "Clear bought"
- [x] C2 Suggestions: exactly 4, "Suggest again" without repeats, time ranges as a hard filter (AI retry, then graph), meal filter with `MealType` / `SUITS`, 6 new classic breakfasts (56 recipes)
- [x] C3 Meal plan: meals + mode (every day / batch cooking), portions, fridge life, per-day expiry and quantity simulation, replace one dish, new plan, combined shopping list
- [x] C4 Servings stepper with friendly rounding and a backend re-check of what is at home
- [x] C5 `scripts/demo.sh` with `--strictPort` and port / `VITE_API_URL` checks; README Troubleshooting

Part C decisions:
- A bought line stays ticked in the list (so "Clear bought" has something to clear); "Bought all" clears the whole list. Shelf-life estimates for "Bought all" run in parallel.
- Time range bounds are inclusive (a 20-minute recipe fits "up to 20" and "20-40"). `cook_time_minutes` is the total time.
- Near-duplicates ("Яичница с шпинатом" vs "Яичница со шпинатом") are matched by word stems (Jaccard >= 0.75). For lunch and dinner, AI dishes that are clearly breakfast (omelette, porridge, frittata, pancakes...) are dropped and retried.
- The planner (`graph/planner.py`) is deterministic over a candidate pool (AI ideas for the plan, generated in parallel, + graph recipes). Batch mode uses "diagonal lanes": with lunch + dinner, dish A covers lunch 1, dinner 2, lunch 3 and dish B the opposite, so a day never has the same dish twice.
- AI `fridge_life_days` is capped (eggs, salads, pancakes, toasts 1 day; fish 2; anything 3).
- Day 1 = today. A product with `days_left = n` can be used on days 1..n+1.
- In the plan's shopping list, "not enough" items with a tiny shortfall (< 20 g or < 15 %) are skipped.
- `kitchen.rl` was rebuilt from a fresh SQLite DB after the seed change.

## Relate API (verified with relate-db 1.6.0 in backend/.venv)

- `pip install relate-db==1.6.0`, `import relate`.
- `relate.connect("path/file.rl")` opens (creates) a **single-file store**; any other path is a directory store; `":memory:"` is in-memory.
- `conn.execute(cypher, params_dict)` returns a cursor; rows are `relate.Record` (dict subclass). Autocommit by default; `conn.autocommit=False` + `conn.commit()/rollback()` for explicit transactions.
- `conn.flush()` checkpoints, `conn.close()` checkpoints and closes. WAL with fsync per commit (durability "full").
- Works: `MERGE ... ON CREATE SET`, `UNWIND`, `OPTIONAL MATCH`, `collect({map})`, list comprehensions `[n IN nodes(p) | n.name]`, `any()`, variable-length paths, `shortestPath`, `CALL {}` subqueries, `CREATE CONSTRAINT/INDEX IF NOT EXISTS`, `DETACH DELETE`.
- Does NOT work as in Neo4j: `date('...') - date()` (type mismatch). `date() + duration({days: 3})` does work. **Decision:** dates are stored as ISO strings; the app does date math in Python, example queries compare with `toString(date() + duration(...))`.
- `EXISTS { MATCH ... }` subqueries, pattern predicates in `WHERE NOT (a)-[:R]->(b)`, label expressions `n:A OR n:B` work.
- Connections are **thread-affine** (`threadsafety = 1`): using one from another thread raises `ProgrammingError`.
- **One writable open per store file across processes**; a second `connect()` in the same process also fails with `storage locked`. A `.rl` file cannot be opened read-only while a writer holds it.

## Decisions

- **One graph worker thread per process.** `graph/store.py` owns the only connection on a dedicated single-thread executor; every query is submitted there. This satisfies thread affinity, serializes writes, and avoids "storage locked" inside Django's threaded dev server.
- The store opens lazily on first query, so `runserver`'s autoreloader parent process never holds the lock.
- Management commands (`seed_graph`, `seed_demo`, `sync_graph`) need the server stopped (the file has a single writer). The error message says so.
- Store path: `backend/data/kitchen.rl` (env `RELATE_STORE_PATH`). Committed to git with the seed knowledge + demo user.
- Django/Postgres stays the source of truth for users, auth, products and quantities. People (who I cook for), allergies, diets, dislikes, recipes and cooking memory live in the graph.
- Database: Postgres when any `POSTGRES_*` variable is set, otherwise SQLite (`backend/db.sqlite3`). `DB_ENGINE=sqlite|postgres` forces one.
- The AI is asked to tag each ingredient with a `graph_name` from the graph vocabulary; free-text names go through a synonym/fuzzy matcher (EN+RU). Learned matches are stored on the Ingredient as `aliases` so they are not recomputed.
- Allergen safety net: names that do not map to a graph ingredient are also scanned against allergen keywords.
- Allergen conflict: one repair request to the AI with the graph path as explanation; if that fails or there is no AI, deterministic substitution through `SUBSTITUTE_FOR` (only substitutes that are themselves safe); if no safe substitute exists, the recipe is blocked with the reason.
- Diet violation / dislike: warning with a suggested substitute, not a block.
- Product name: **FridgeGraph**.
- The user's own `backend/.env` points at `data/personal.rl` (gitignored), so daily use never touches the committed demo store. `scripts/demo.sh` and `make seed` force `DB_ENGINE=sqlite` and `data/kitchen.rl`.
- The committed store is always rebuilt from a fresh SQLite DB (`make seed`), so the demo user is `user_id = 1` in both.
- In AI mode the app adds one classic graph recipe next to the AI ideas (familiar fallback, and it shows the graph fix when relevant).
- The demo's favourite "Pasta with basil pesto" makes the allergy fix visible on "Cook again" with Aigerim selected; the AI itself almost always respects the NEVER USE list.
- Products with no amount are never deducted by "I cooked this".
