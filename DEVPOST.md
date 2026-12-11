# FridgeGraph — Devpost submission text

**Tagline:** An AI cook with a memory and a conscience: Relate gives the AI the right context, checks every recipe for allergies, and remembers what you cook.

## Inspiration

Every week some spinach or milk goes bad in my fridge, and every evening I ask the same question: what can I cook from what I have? AI recipe tools are good at ideas, but they get a flat list of products. They do not know that my friend Aigerim is allergic to nuts, that I made borsch two days ago, or that sunflower seeds can replace pine nuts. That missing knowledge is connected by nature: products are ingredients, ingredients contain allergens, people have allergies. So the theme "Context, connected" fit the problem exactly.

## What it does

FridgeGraph is a kitchen inventory app with an AI cook.

- You track products with amounts and expiry dates (the AI estimates the date if you skip it). English and Russian names both work: "помидоры черри" becomes the Tomato ingredient.
- You choose who you cook for (me, or me plus friends with their allergies, diets and dislikes), an optional time limit and a wish ("something hot").
- **Context:** the app pulls a compact subgraph from Relate (what expires soon, what is low, staples, everyone's allergies and diets, ingredients ruled out, substitutes at home, good pairings, what I cooked this week, what I rated highly) and gives it to the AI.
- **Validation:** every AI recipe is checked against the graph. An allergen path `Pine nuts -CONTAINS-> Tree nuts <-ALLERGIC_TO- Aigerim` makes the app ask the AI to fix the recipe, or swap in a safe substitute from the graph, or block the recipe with a clear reason. For every ingredient it shows: at home (and if there is enough), staple, missing but replaceable with something you have (with a ratio), or to buy.
- Each card shows **"Graph-checked: safe for Aigerim and 1 more"** and a **Why?** button with the real graph paths.
- **Memory:** "I cooked this" takes the used amounts out of the inventory and writes the meal, its ingredients and the rating into the graph. "Save" and "Not for me" are remembered too, so the next suggestions get better.
- **Offline fallback:** without an OpenAI key, or when the API fails, recommendations come from the graph alone (50 built-in home recipes plus your saved ones), with the same checks and explanations.

## How we built it

- **Relate** (`relate-db` 1.6.0) runs embedded inside the Django process in **single-file mode**: the whole knowledge graph and the demo user live in `backend/data/kitchen.rl`, committed to the repository.
- The graph has Users, People, Products, Ingredients (EN + RU synonyms), Allergens, Diets, Categories, Recipes and CookEvents, connected by HAS, IS_A, COOKS_FOR, ALLERGIC_TO, FOLLOWS, DISLIKES, NEEDS, CONTAINS, VIOLATES, SUBSTITUTE_FOR (with ratio and note), PAIRS_WELL_WITH, COOKED, RATED, SAVED and REJECTED.
- A seed command loads 112 ingredients, the 14 major allergens, 6 diets, 91 substitutions, 42 pairings and 50 real recipes with gram amounts, including Central Asian classics (plov, lagman, beshbarmak, manty, baursaks) and post-Soviet home food (borsch, syrniki, oladyi, olivier).
- Every Cypher statement is a named, parameterized constant in one file. The key queries are multi-hop patterns, and the matched path is exactly what the UI shows under "Why?".
- Django + DRF + JWT keep users, auth and product quantities in SQLite or PostgreSQL. Signals mirror products into the graph after each commit; `sync_graph` repairs drift.
- OpenAI structured outputs return recipes as strict JSON, with a `graph_name` for each ingredient so the answer maps back to graph nodes.
- React + Vite frontend with an EN/RU switch.
- 39 tests, including graph tests on a temporary Relate store with OpenAI mocked.

## Challenges we ran into

- **Concurrency.** Relate connections are thread-affine and a store file has one writer. Django's dev server is multi-threaded. We solved it with one connection on one dedicated worker thread that runs every query, opened lazily so the auto-reloader never holds the lock, and closed cleanly at exit so the WAL is checkpointed into the file.
- **Dates.** Subtracting dates in Cypher did not work the way we expected, so dates are ISO strings and day math happens in Python (adding a duration to `date()` does work, and the example queries use it).
- **Messy names.** "Milk 2.5%", "картошка молодая", "Shrimps" all have to become graph nodes. A synonym index with simple stemming and fuzzy matching handles most of them; the LLM handles the rest once, and the answer is stored on the ingredient as an alias.
- **Trusting the AI.** The AI usually follows the allergy rules in the context, but "usually" is not enough for allergies. The graph check runs on every answer, and names that do not match any node are still scanned for allergen keywords.

## Accomplishments that we're proud of

- The explanation and the safety check are the same graph query. The user sees why a recipe is safe, not just a green tick.
- It works fully offline with no API key, which also makes it easy for judges to run.
- One command (`make demo`) runs the whole demo on SQLite with the committed store. No Docker needed.
- It is an app I actually use for my own kitchen.

## What we learned

- Graphs are a natural shape for "context engineering": a small subgraph around the user is far better AI input than a flat product list.
- An embedded graph database changes the deployment story: the knowledge base is just a file you can commit, copy and open.
- Explainable paths build trust in AI output much more than a confidence score.

## What's next for FridgeGraph

- Add products from one line of text or a photo of a receipt.
- A shopping list and "buy 1-3 items to unlock the most recipes" as a graph query that respects allergies.
- A step-by-step cooking mode for the phone, a "use today" morning summary, and a 3-day meal plan that uses the most expiring food.
- Vector search over recipes with Relate's vector index.

## Built with

relate, neo4j, cypher, python, django, django-rest-framework, openai, react, vite, sqlite, postgresql, jwt
