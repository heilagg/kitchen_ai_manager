// Example Cypher queries for the committed FridgeGraph store (backend/data/kitchen.rl).
// Run them all with:  python scripts/explore_graph.py
// Each query starts with a "// ==" title line and ends with a semicolon.

// == 1. What is in the store
MATCH (n)
RETURN labels(n)[0] AS label, count(n) AS nodes
ORDER BY nodes DESC;

// == 2. Who does the demo user cook for, and what must be avoided
MATCH (:User {username: 'demo'})-[:COOKS_FOR]->(p:Person)
OPTIONAL MATCH (p)-[:ALLERGIC_TO]->(a:Allergen)
OPTIONAL MATCH (p)-[:FOLLOWS]->(d:Diet)
RETURN p.name AS person, collect(DISTINCT a.name) AS allergies, collect(DISTINCT d.name) AS diets;

// == 3. Allergy safety path: ingredients that must never reach Aigerim's plate
MATCH (i:Ingredient)-[:CONTAINS]->(a:Allergen)<-[:ALLERGIC_TO]-(p:Person {name: 'Aigerim'})
RETURN i.name AS ingredient, a.name AS allergen, p.name AS person
ORDER BY ingredient;

// == 4. What is at home and expiring first (product -IS_A-> ingredient)
MATCH (:User {username: 'demo'})-[:HAS]->(pr:Product)-[:IS_A]->(i:Ingredient)
WHERE pr.status = 'active'
RETURN pr.name AS product, i.name AS ingredient, pr.quantity AS qty, pr.unit AS unit, pr.expiration_date AS expires
ORDER BY expires
LIMIT 8;

// == 5. Missing ingredient, but a substitute is at home (3-hop path)
MATCH (u:User {username: 'demo'})-[:HAS]->(pr:Product)-[:IS_A]->(alt:Ingredient)-[s:SUBSTITUTE_FOR]->(missing:Ingredient)
WHERE NOT (u)-[:HAS]->(:Product)-[:IS_A]->(missing)
RETURN missing.name AS missing, alt.name AS use_instead, pr.name AS your_product, s.ratio AS ratio, s.note AS note
LIMIT 10;

// == 6. Classic recipes that use what expires in the next 3 days, and are safe for Aigerim
MATCH (u:User {username: 'demo'})-[:HAS]->(pr:Product)-[:IS_A]->(i:Ingredient)<-[:NEEDS]-(r:Recipe)
WHERE pr.expiration_date <= toString(date() + duration({days: 3})) AND r.source = 'seed'
  AND NOT EXISTS {
    MATCH (r)-[:NEEDS]->(:Ingredient)-[:CONTAINS]->(:Allergen)<-[:ALLERGIC_TO]-(:Person {name: 'Aigerim'})
  }
RETURN r.title AS recipe, collect(DISTINCT i.name) AS uses_from_home, count(DISTINCT i) AS hits
ORDER BY hits DESC
LIMIT 5;

// == 7. Cooking memory: what the demo user cooked and how it was rated
MATCH (u:User {username: 'demo'})-[:COOKED]->(e:CookEvent)-[:OF]->(r:Recipe)
OPTIONAL MATCH (u)-[rt:RATED]->(r)
RETURN e.date AS date, r.title AS recipe, rt.stars AS stars
ORDER BY date DESC;

// == 8. Pesto for a nut-allergic friend: safe substitutes for every unsafe ingredient
MATCH (:Recipe {rid: 'seed:pesto_pasta'})-[:NEEDS]->(bad:Ingredient)-[:CONTAINS]->(a:Allergen)<-[:ALLERGIC_TO]-(p:Person {name: 'Aigerim'})
MATCH (alt:Ingredient)-[s:SUBSTITUTE_FOR]->(bad)
WHERE NOT (alt)-[:CONTAINS]->(a)
RETURN bad.name AS unsafe, a.name AS allergen, collect(alt.name + ' x' + toString(s.ratio)) AS safe_substitutes;
