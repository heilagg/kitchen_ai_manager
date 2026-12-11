"""Every Cypher statement the app runs, as named, parameterized constants.

User input only ever reaches Relate through $parameters, never by string
concatenation. Per-user data is always anchored on (:User {user_id: $uid}).
"""

# --- schema ---------------------------------------------------------------
SCHEMA = [
    "CREATE CONSTRAINT ingredient_name IF NOT EXISTS FOR (i:Ingredient) REQUIRE i.name IS UNIQUE",
    "CREATE CONSTRAINT allergen_name IF NOT EXISTS FOR (a:Allergen) REQUIRE a.name IS UNIQUE",
    "CREATE CONSTRAINT diet_name IF NOT EXISTS FOR (d:Diet) REQUIRE d.name IS UNIQUE",
    "CREATE CONSTRAINT recipe_rid IF NOT EXISTS FOR (r:Recipe) REQUIRE r.rid IS UNIQUE",
    "CREATE CONSTRAINT user_uid IF NOT EXISTS FOR (u:User) REQUIRE u.user_id IS UNIQUE",
    "CREATE CONSTRAINT person_pid IF NOT EXISTS FOR (p:Person) REQUIRE p.pid IS UNIQUE",
    "CREATE CONSTRAINT product_id IF NOT EXISTS FOR (p:Product) REQUIRE p.product_id IS UNIQUE",
    "CREATE INDEX product_user IF NOT EXISTS FOR (p:Product) ON (p.user_id)",
    "CREATE INDEX category_name IF NOT EXISTS FOR (c:Category) ON (c.name)",
    "CREATE CONSTRAINT meal_type_name IF NOT EXISTS FOR (m:MealType) REQUIRE m.name IS UNIQUE",
]

# Meal types (breakfast / lunch / dinner) a recipe suits.
SEED_MEAL_TYPES = """
UNWIND $names AS name
MERGE (:MealType {name: name})
"""

# Replace a recipe's SUITS edges (idempotent).
SET_RECIPE_MEALS = """
MATCH (r:Recipe {rid: $rid})
OPTIONAL MATCH (r)-[old:SUITS]->(:MealType)
DELETE old
WITH DISTINCT r
UNWIND $meals AS meal
MATCH (m:MealType {name: meal})
MERGE (r)-[:SUITS]->(m)
"""

# --- shared knowledge (seed_graph) ----------------------------------------
# Allergens with keyword lists (safety net for unmatched names).
SEED_ALLERGENS = """
UNWIND $rows AS row
MERGE (a:Allergen {name: row.name})
SET a.keywords = row.keywords
"""

SEED_DIETS = """
UNWIND $names AS name
MERGE (:Diet {name: name})
"""

# Ingredients, their category, and what they contain / violate.
SEED_INGREDIENTS = """
UNWIND $rows AS row
MERGE (i:Ingredient {name: row.name})
ON CREATE SET i.aliases = []
SET i.synonyms = row.synonyms, i.category = row.category,
    i.is_staple = row.is_staple, i.piece_g = row.piece_g
MERGE (c:Category {name: row.category})
MERGE (i)-[:IN_CATEGORY]->(c)
WITH i, row
UNWIND row.allergens AS allergen
MATCH (a:Allergen {name: allergen})
MERGE (i)-[:CONTAINS]->(a)
"""

SEED_VIOLATES = """
UNWIND $rows AS row
MATCH (i:Ingredient {name: row.name}), (d:Diet {name: row.diet})
MERGE (i)-[:VIOLATES]->(d)
"""

# (alt)-[:SUBSTITUTE_FOR]->(original): "alt can replace original".
SEED_SUBSTITUTES = """
UNWIND $rows AS row
MATCH (alt:Ingredient {name: row.alt}), (orig:Ingredient {name: row.original})
MERGE (alt)-[s:SUBSTITUTE_FOR]->(orig)
SET s.ratio = row.ratio, s.note = row.note
"""

SEED_PAIRS = """
UNWIND $rows AS row
MATCH (a:Ingredient {name: row.a}), (b:Ingredient {name: row.b})
MERGE (a)-[:PAIRS_WELL_WITH]->(b)
"""

# Recipes: replace the NEEDS list so the command stays idempotent.
UPSERT_RECIPE = """
MERGE (r:Recipe {rid: $rid})
SET r.title = $title, r.title_ru = $title_ru, r.steps = $steps, r.cook_time = $cook_time,
    r.servings = $servings, r.difficulty = $difficulty, r.kcal_per_serving = $kcal_per_serving,
    r.source = $source, r.owner_id = $owner_id, r.short_description = $short_description,
    r.fridge_life_days = $fridge_life_days
WITH r
OPTIONAL MATCH (r)-[old:NEEDS]->()
DELETE old
"""

ADD_RECIPE_NEEDS = """
MATCH (r:Recipe {rid: $rid})
UNWIND $needs AS need
MATCH (i:Ingredient {name: need.name})
MERGE (r)-[n:NEEDS]->(i)
SET n.amount_g = need.amount_g, n.optional = need.optional, n.label = need.label
"""

# --- vocabulary / matching ------------------------------------------------
ALL_INGREDIENTS = """
MATCH (i:Ingredient)
RETURN i.name AS name, i.synonyms AS synonyms, i.aliases AS aliases,
       i.category AS category, i.is_staple AS is_staple, i.piece_g AS piece_g
ORDER BY name
"""

ALL_ALLERGENS = "MATCH (a:Allergen) RETURN a.name AS name, a.keywords AS keywords ORDER BY name"
ALL_DIETS = "MATCH (d:Diet) RETURN d.name AS name ORDER BY name"

# Remember a learned name -> ingredient match (fuzzy or LLM) for next time.
ADD_ALIAS = """
MATCH (i:Ingredient {name: $name})
SET i.aliases = CASE WHEN $alias IN coalesce(i.aliases, []) THEN i.aliases
                     ELSE coalesce(i.aliases, []) + $alias END
"""

# --- users, people --------------------------------------------------------
ENSURE_USER = """
MERGE (u:User {user_id: $uid})
SET u.username = $username
"""

ENSURE_SELF_PERSON = """
MATCH (u:User {user_id: $uid})
MERGE (p:Person {pid: $pid})
ON CREATE SET p.name = $name, p.user_id = $uid, p.is_self = true
MERGE (u)-[:COOKS_FOR]->(p)
"""

SELF_MIGRATED = """
MATCH (p:Person {pid: $pid})
RETURN coalesce(p.profile_migrated, false) AS migrated
"""

SET_SELF_MIGRATED = "MATCH (p:Person {pid: $pid}) SET p.profile_migrated = true"

RENAME_PERSON = """
MATCH (:User {user_id: $uid})-[:COOKS_FOR]->(p:Person {pid: $pid})
SET p.name = $name
"""

PEOPLE = """
MATCH (u:User {user_id: $uid})-[:COOKS_FOR]->(p:Person)
OPTIONAL MATCH (p)-[:ALLERGIC_TO]->(a:Allergen)
WITH p, collect(DISTINCT a.name) AS allergies
OPTIONAL MATCH (p)-[:FOLLOWS]->(d:Diet)
WITH p, allergies, collect(DISTINCT d.name) AS diets
OPTIONAL MATCH (p)-[:DISLIKES]->(i:Ingredient)
RETURN p.pid AS pid, p.name AS name, coalesce(p.is_self, false) AS is_self,
       allergies, diets, collect(DISTINCT i.name) AS dislikes
ORDER BY is_self DESC, name
"""

UPSERT_PERSON = """
MATCH (u:User {user_id: $uid})
MERGE (p:Person {pid: $pid})
ON CREATE SET p.user_id = $uid, p.is_self = false
SET p.name = $name
MERGE (u)-[:COOKS_FOR]->(p)
"""

# Replace a person's allergies / diets / dislikes with the given lists.
CLEAR_PERSON_PREFS = """
MATCH (:User {user_id: $uid})-[:COOKS_FOR]->(p:Person {pid: $pid})
OPTIONAL MATCH (p)-[r:ALLERGIC_TO|FOLLOWS|DISLIKES]->()
DELETE r
"""

SET_PERSON_ALLERGIES = """
MATCH (:User {user_id: $uid})-[:COOKS_FOR]->(p:Person {pid: $pid})
UNWIND $names AS name
MATCH (a:Allergen {name: name})
MERGE (p)-[:ALLERGIC_TO]->(a)
"""

SET_PERSON_DIETS = """
MATCH (:User {user_id: $uid})-[:COOKS_FOR]->(p:Person {pid: $pid})
UNWIND $names AS name
MATCH (d:Diet {name: name})
MERGE (p)-[:FOLLOWS]->(d)
"""

SET_PERSON_DISLIKES = """
MATCH (:User {user_id: $uid})-[:COOKS_FOR]->(p:Person {pid: $pid})
UNWIND $names AS name
MATCH (i:Ingredient {name: name})
MERGE (p)-[:DISLIKES]->(i)
"""

DELETE_PERSON = """
MATCH (:User {user_id: $uid})-[:COOKS_FOR]->(p:Person {pid: $pid})
WHERE coalesce(p.is_self, false) = false
DETACH DELETE p
"""

# --- products (synced from Django) ---------------------------------------
UPSERT_PRODUCT = """
MERGE (u:User {user_id: $uid})
MERGE (p:Product {product_id: $product_id})
SET p.user_id = $uid, p.name = $name, p.quantity = $quantity, p.unit = $unit,
    p.expiration_date = $expiration_date, p.status = $status
MERGE (u)-[:HAS]->(p)
WITH p
OPTIONAL MATCH (p)-[old:IS_A]->()
DELETE old
"""

LINK_PRODUCT_INGREDIENT = """
MATCH (p:Product {product_id: $product_id}), (i:Ingredient {name: $ingredient})
MERGE (p)-[:IS_A]->(i)
"""

DELETE_PRODUCT = "MATCH (p:Product {product_id: $product_id}) DETACH DELETE p"

USER_PRODUCT_IDS = "MATCH (:User {user_id: $uid})-[:HAS]->(p:Product) RETURN p.product_id AS product_id"

# Products at home with the ingredient they are.
HOME_PRODUCTS = """
MATCH (u:User {user_id: $uid})-[:HAS]->(p:Product)
WHERE p.status = 'active' AND (p.quantity IS NULL OR p.quantity > 0)
OPTIONAL MATCH (p)-[:IS_A]->(i:Ingredient)
RETURN p.product_id AS product_id, p.name AS name, p.quantity AS quantity, p.unit AS unit,
       p.expiration_date AS expiration_date, i.name AS ingredient, i.piece_g AS piece_g
"""

STAPLES = """
MATCH (u:User {user_id: $uid})
OPTIONAL MATCH (u)-[:ALWAYS_HAS]->(mine:Ingredient)
WITH collect(mine.name) AS mine
MATCH (i:Ingredient {is_staple: true})
RETURN mine, collect(i.name) AS defaults
"""

SET_ALWAYS_HAS = """
MATCH (u:User {user_id: $uid})
UNWIND $names AS name
MATCH (i:Ingredient {name: name})
MERGE (u)-[:ALWAYS_HAS]->(i)
"""

# --- context subgraph -----------------------------------------------------
# Constraints of the selected people: allergens, diets, dislikes.
PEOPLE_CONSTRAINTS = """
MATCH (u:User {user_id: $uid})-[:COOKS_FOR]->(p:Person)
WHERE p.pid IN $pids
OPTIONAL MATCH (p)-[:ALLERGIC_TO]->(a:Allergen)
WITH p, collect(DISTINCT a.name) AS allergens
OPTIONAL MATCH (p)-[:FOLLOWS]->(d:Diet)
WITH p, allergens, collect(DISTINCT d.name) AS diets
OPTIONAL MATCH (p)-[:DISLIKES]->(i:Ingredient)
RETURN p.pid AS pid, p.name AS name, allergens, diets, collect(DISTINCT i.name) AS dislikes
"""

# Ingredients the AI must not use for these people, with the reason path:
# (Ingredient)-[:CONTAINS]->(Allergen)<-[:ALLERGIC_TO]-(Person).
FORBIDDEN_INGREDIENTS = """
MATCH (u:User {user_id: $uid})-[:COOKS_FOR]->(p:Person)-[:ALLERGIC_TO]->(a:Allergen)<-[:CONTAINS]-(i:Ingredient)
WHERE p.pid IN $pids
RETURN i.name AS ingredient, a.name AS allergen, collect(DISTINCT p.name) AS people
ORDER BY ingredient
"""

DIET_FORBIDDEN = """
MATCH (u:User {user_id: $uid})-[:COOKS_FOR]->(p:Person)-[:FOLLOWS]->(d:Diet)<-[:VIOLATES]-(i:Ingredient)
WHERE p.pid IN $pids
RETURN i.name AS ingredient, d.name AS diet, collect(DISTINCT p.name) AS people
"""

# Substitutes available at home: (your product)-[:IS_A]->(alt)-[:SUBSTITUTE_FOR]->(missing).
SUBSTITUTES_AT_HOME = """
MATCH (u:User {user_id: $uid})-[:HAS]->(p:Product)-[:IS_A]->(alt:Ingredient)-[s:SUBSTITUTE_FOR]->(orig:Ingredient)
WHERE p.status = 'active' AND (p.quantity IS NULL OR p.quantity > 0)
  AND NOT (u)-[:HAS]->(:Product {status: 'active'})-[:IS_A]->(orig)
RETURN orig.name AS original, alt.name AS substitute, p.name AS product, s.ratio AS ratio, s.note AS note
LIMIT 40
"""

PAIRINGS_FOR = """
MATCH (a:Ingredient)-[:PAIRS_WELL_WITH]-(b:Ingredient)
WHERE a.name IN $names
RETURN a.name AS ingredient, collect(DISTINCT b.name) AS pairs_with
"""

# Seed/saved recipes that use the expiring ingredients (inspiration for the AI).
RECIPES_USING = """
MATCH (r:Recipe)-[:NEEDS]->(i:Ingredient)
WHERE i.name IN $names AND (r.owner_id IS NULL OR r.owner_id = $uid)
RETURN r.title AS title, collect(i.name) AS uses, count(i) AS hits
ORDER BY hits DESC, title
LIMIT 8
"""

RECENTLY_COOKED = """
MATCH (u:User {user_id: $uid})-[:COOKED]->(e:CookEvent)-[:OF]->(r:Recipe)
WHERE e.date >= $since
RETURN r.rid AS rid, r.title AS title, e.date AS date
ORDER BY date DESC
"""

LIKED_RECIPES = """
MATCH (u:User {user_id: $uid})-[rt:RATED]->(r:Recipe)
WHERE rt.stars >= 4
RETURN r.rid AS rid, r.title AS title, rt.stars AS stars
ORDER BY stars DESC
LIMIT 6
"""

REJECTED_RECIPES = """
MATCH (u:User {user_id: $uid})-[:REJECTED]->(r:Recipe)
RETURN r.rid AS rid, r.title AS title
"""

# --- validation -----------------------------------------------------------
# Allergen paths from the recipe's ingredients to the selected people.
ALLERGEN_PATHS = """
MATCH (u:User {user_id: $uid})-[:COOKS_FOR]->(p:Person)-[:ALLERGIC_TO]->(a:Allergen)<-[:CONTAINS]-(i:Ingredient)
WHERE p.pid IN $pids AND i.name IN $names
RETURN i.name AS ingredient, a.name AS allergen, p.pid AS pid, p.name AS person
"""

DIET_PATHS = """
MATCH (u:User {user_id: $uid})-[:COOKS_FOR]->(p:Person)-[:FOLLOWS]->(d:Diet)<-[:VIOLATES]-(i:Ingredient)
WHERE p.pid IN $pids AND i.name IN $names
RETURN i.name AS ingredient, d.name AS diet, p.name AS person
"""

DISLIKE_PATHS = """
MATCH (u:User {user_id: $uid})-[:COOKS_FOR]->(p:Person)-[:DISLIKES]->(i:Ingredient)
WHERE p.pid IN $pids AND i.name IN $names
RETURN i.name AS ingredient, p.name AS person
"""

# All substitutes for the given ingredients, with what each substitute contains
# and violates, so Python can keep only substitutes that are safe for everyone.
SUBSTITUTE_OPTIONS = """
MATCH (alt:Ingredient)-[s:SUBSTITUTE_FOR]->(orig:Ingredient)
WHERE orig.name IN $names
OPTIONAL MATCH (alt)-[:CONTAINS]->(a:Allergen)
WITH alt, s, orig, collect(a.name) AS alt_allergens
OPTIONAL MATCH (alt)-[:VIOLATES]->(d:Diet)
RETURN orig.name AS original, alt.name AS substitute, s.ratio AS ratio, s.note AS note,
       alt_allergens, collect(d.name) AS alt_violates
"""

# --- offline recommendations ---------------------------------------------
# Time range and meal type are hard filters (the meal through (r)-[:SUITS]->(:MealType)).
CANDIDATE_RECIPES = """
MATCH (r:Recipe)
WHERE (r.owner_id IS NULL OR r.owner_id = $uid)
  AND ($max_minutes IS NULL OR r.cook_time <= $max_minutes)
  AND ($min_minutes IS NULL OR r.cook_time >= $min_minutes)
  AND ($meal IS NULL OR (r)-[:SUITS]->(:MealType {name: $meal}))
  AND NOT (:User {user_id: $uid})-[:REJECTED]->(r)
MATCH (r)-[n:NEEDS]->(i:Ingredient)
WITH r, collect({name: i.name, amount_g: n.amount_g, optional: n.optional, label: n.label}) AS needs
OPTIONAL MATCH (r)-[:SUITS]->(m:MealType)
RETURN r.rid AS rid, r.title AS title, r.title_ru AS title_ru, r.steps AS steps,
       r.cook_time AS cook_time, r.servings AS servings, r.difficulty AS difficulty,
       r.kcal_per_serving AS kcal_per_serving, r.source AS source,
       r.short_description AS short_description, r.fridge_life_days AS fridge_life_days,
       needs, collect(m.name) AS meals
"""

RECIPE_BY_RID = """
MATCH (r:Recipe {rid: $rid})
WHERE r.owner_id IS NULL OR r.owner_id = $uid
OPTIONAL MATCH (r)-[n:NEEDS]->(i:Ingredient)
WITH r, collect({name: i.name, amount_g: n.amount_g, optional: n.optional, label: n.label}) AS needs
OPTIONAL MATCH (r)-[:SUITS]->(m:MealType)
RETURN r.rid AS rid, r.title AS title, r.title_ru AS title_ru, r.steps AS steps,
       r.cook_time AS cook_time, r.servings AS servings, r.difficulty AS difficulty,
       r.kcal_per_serving AS kcal_per_serving, r.source AS source,
       r.short_description AS short_description, r.fridge_life_days AS fridge_life_days,
       needs, collect(m.name) AS meals
"""

# --- memory ---------------------------------------------------------------
RECORD_COOK = """
MATCH (u:User {user_id: $uid}), (r:Recipe {rid: $rid})
CREATE (e:CookEvent {eid: $eid, user_id: $uid, date: $date, stars: $stars, people: $people})
CREATE (u)-[:COOKED]->(e)-[:OF]->(r)
"""

RATE_RECIPE = """
MATCH (u:User {user_id: $uid}), (r:Recipe {rid: $rid})
MERGE (u)-[rt:RATED]->(r)
SET rt.stars = $stars
"""

SAVE_RECIPE = """
MATCH (u:User {user_id: $uid}), (r:Recipe {rid: $rid})
MERGE (u)-[:SAVED]->(r)
"""

UNSAVE_RECIPE = """
MATCH (:User {user_id: $uid})-[s:SAVED]->(:Recipe {rid: $rid})
DELETE s
"""

REJECT_RECIPE = """
MATCH (u:User {user_id: $uid}), (r:Recipe {rid: $rid})
MERGE (u)-[:REJECTED]->(r)
"""

MY_RECIPES = """
MATCH (u:User {user_id: $uid})-[rel:SAVED|COOKED|RATED]->(x)
OPTIONAL MATCH (x)-[:OF]->(cooked:Recipe)
WITH u, CASE WHEN x:Recipe THEN x ELSE cooked END AS r
WHERE r IS NOT NULL
WITH DISTINCT u, r
OPTIONAL MATCH (u)-[:COOKED]->(e:CookEvent)-[:OF]->(r)
WITH u, r, count(e) AS times_cooked, max(e.date) AS last_cooked
OPTIONAL MATCH (u)-[rt:RATED]->(r)
OPTIONAL MATCH (u)-[s:SAVED]->(r)
RETURN r.rid AS rid, r.title AS title, r.source AS source, r.cook_time AS cook_time,
       times_cooked, last_cooked, rt.stars AS stars, s IS NOT NULL AS saved
ORDER BY last_cooked DESC, title
"""

# --- stats / explore ------------------------------------------------------
LABEL_COUNTS = """
MATCH (n)
RETURN labels(n)[0] AS label, count(n) AS count
ORDER BY count DESC
"""

REL_COUNT = "MATCH ()-[r]->() RETURN count(r) AS count"

USER_GRAPH_SIZE = """
MATCH (u:User {user_id: $uid})-[r]->(x)
RETURN count(DISTINCT x) AS nodes, count(r) AS rels
"""

# --- maintenance (tests / reset) -------------------------------------------
RESET_USER_NODES = """
MATCH (n)
WHERE n:User OR n:Person OR n:Product OR n:CookEvent
DETACH DELETE n
"""

RESET_USER_RECIPES = "MATCH (r:Recipe) WHERE r.owner_id IS NOT NULL DETACH DELETE r"

# Remove everything one user owns in the graph (used by seed_demo to rebuild the demo user).
RESET_ONE_USER = """
MATCH (n)
WHERE n.user_id = $uid OR n.owner_id = $uid
DETACH DELETE n
"""

# --- shopping --------------------------------------------------------------
# Recipes that are 1-2 ingredients away from cookable: required, non-staple
# ingredients the user does not have at home.
RECIPES_NEARLY_COOKABLE = """
MATCH (u:User {user_id: $uid})
MATCH (r:Recipe)-[n:NEEDS]->(i:Ingredient)
WHERE (r.owner_id IS NULL OR r.owner_id = $uid)
  AND NOT (u)-[:REJECTED]->(r)
  AND coalesce(n.optional, false) = false
  AND coalesce(i.is_staple, false) = false
  AND NOT (u)-[:ALWAYS_HAS]->(i)
  AND NOT (u)-[:HAS]->(:Product {status: 'active'})-[:IS_A]->(i)
WITH r, collect(i.name) AS missing
WHERE size(missing) <= 2
MATCH (r)-[:NEEDS]->(any:Ingredient)
RETURN r.rid AS rid, r.title AS title, r.title_ru AS title_ru, missing, collect(any.name) AS needs
"""
