"""Tests for the Relate graph layer: seed, context, validation, memory, fallback, auth."""

import os
import shutil
import tempfile
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from .graph import queries as Q
from .graph import service as S
from .graph import store
from .graph.matching import match_ingredient
from .graph.seed import seed_knowledge
from .models import Product, UserProfile

_TMP = None


def setUpModule():
    global _TMP
    _TMP = tempfile.mkdtemp(prefix="kitchen-graph-test-")
    store.configure(os.path.join(_TMP, "test.rl"), create=True)
    seed_knowledge()


def tearDownModule():
    store.close()
    store.configure()  # back to settings.RELATE_STORE_PATH (not opened until used)
    shutil.rmtree(_TMP, ignore_errors=True)


def reset_user_graph():
    store.run(Q.RESET_USER_NODES)
    store.run(Q.RESET_USER_RECIPES)
    S.forget_ensured()


class GraphTestCase(APITestCase):
    def setUp(self):
        reset_user_graph()
        self.user = User.objects.create_user(username="cook", password="password123")
        self.client.force_authenticate(user=self.user)
        S.ensure_user(self.user)

    def add_product(self, name, quantity, unit, days):
        with self.captureOnCommitCallbacks(execute=True):
            return Product.objects.create(
                user=self.user, name=name, quantity=quantity, unit=unit,
                expiration_date=date.today() + timedelta(days=days),
            )

    def add_friend_with_nut_allergy(self):
        person, _ = S.save_person(self.user.id, {"name": "Aigerim", "allergies": ["nuts"]})
        return person


class SeedTests(GraphTestCase):
    def test_seed_creates_store_with_knowledge(self):
        self.assertTrue(os.path.exists(store.path))
        counts = S.stats()["labels"]
        self.assertGreaterEqual(counts["Ingredient"], 80)
        self.assertGreaterEqual(counts["Recipe"], 40)
        self.assertEqual(counts["Allergen"], 14)
        self.assertGreaterEqual(counts["Diet"], 5)

    def test_seed_is_idempotent(self):
        before = S.stats()
        seed_knowledge()
        self.assertEqual(before, S.stats())

    def test_matching_handles_ru_and_en_names(self):
        self.assertEqual(match_ingredient("помидоры черри", remember=False), "Tomato")
        self.assertEqual(match_ingredient("Tomatoes", remember=False), "Tomato")
        self.assertEqual(match_ingredient("молоко 2.5%", remember=False), "Milk")
        self.assertEqual(match_ingredient("кедровые орехи", remember=False), "Pine nuts")


class ContextTests(GraphTestCase):
    def test_context_contains_expiring_products_and_selected_allergies(self):
        self.add_product("Шпинат", 200, "g", 1)
        self.add_product("Pasta", 500, "g", 60)
        friend = self.add_friend_with_nut_allergy()
        ctx = S.build_context(self.user, [S.self_pid(self.user.id), friend["pid"]])
        self.assertEqual([p["ingredient"] for p in ctx["expiring"]], ["Spinach"])
        self.assertIn("Tree nuts", S.context_summary(ctx)["allergens"])
        self.assertIn("Pine nuts", {f["ingredient"] for f in ctx["forbidden"]})
        text = S.context_text(ctx)
        self.assertIn("[USE FIRST]", text)
        self.assertIn("Aigerim: allergic to Tree nuts", text)

    def test_unselected_person_is_not_in_context(self):
        self.add_friend_with_nut_allergy()
        ctx = S.build_context(self.user, [S.self_pid(self.user.id)])
        self.assertEqual(ctx["forbidden"], [])


def pesto_recipe():
    return {
        "title": "Pesto pasta",
        "ingredients": [
            {"name": "Pasta", "graph_name": "Pasta", "amount": "200 g", "amount_g": 200, "optional": False},
            {"name": "Pine nuts", "graph_name": "Pine nuts", "amount": "30 g", "amount_g": 30, "optional": False},
            {"name": "Basil", "graph_name": "Basil", "amount": "40 g", "amount_g": 40, "optional": False},
        ],
        "detailed_steps": ["Blend basil and pine nuts.", "Toss with pasta."],
    }


class ValidationTests(GraphTestCase):
    def setUp(self):
        super().setUp()
        self.add_product("Pasta", 500, "g", 60)
        self.add_product("Sunflower seeds", 100, "g", 60)
        self.friend = self.add_friend_with_nut_allergy()
        self.pids = [S.self_pid(self.user.id), self.friend["pid"]]

    def test_allergen_path_is_found_and_substitute_suggested(self):
        ctx = S.build_context(self.user, self.pids)
        recipe, conflicts = S.validate_recipe(ctx, pesto_recipe())
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]["ingredient"], "Pine nuts")
        self.assertEqual(conflicts[0]["allergen"], "Tree nuts")
        self.assertEqual(conflicts[0]["safe_substitutes"][0]["substitute"], "Sunflower seeds")  # at home
        path = [seg.get("n") or seg.get("r") for seg in recipe["graph"]["paths"][0]["segments"]]
        self.assertIn(["Pine nuts", "CONTAINS", "Tree nuts", "ALLERGIC_TO", "Aigerim"], [path])

        ok, fixes = S.apply_substitutions(recipe, conflicts)
        self.assertTrue(ok)
        recipe, still = S.validate_recipe(ctx, recipe)
        self.assertEqual(still, [])
        self.assertEqual(S.finalize(ctx, recipe, still, original_conflicts=conflicts)["graph"]["status"], "fixed")
        self.assertIn("sunflower seeds", recipe["detailed_steps"][0])

    def test_keyword_safety_net_for_unknown_ingredient(self):
        ctx = S.build_context(self.user, self.pids)
        recipe = {"title": "Cookies", "ingredients": [{"name": "macadamia crumble", "graph_name": "", "amount_g": 20}], "detailed_steps": []}
        _recipe, conflicts = S.validate_recipe(ctx, recipe)
        self.assertEqual(conflicts[0]["allergen"], "Tree nuts")

    def test_no_conflict_when_allergic_person_not_selected(self):
        ctx = S.build_context(self.user, [S.self_pid(self.user.id)])
        _recipe, conflicts = S.validate_recipe(ctx, pesto_recipe())
        self.assertEqual(conflicts, [])

    def test_missing_ingredient_uses_substitute_at_home(self):
        self.add_product("Olive oil", 500, "ml", 200)
        ctx = S.build_context(self.user, self.pids)
        recipe = {"title": "x", "ingredients": [{"name": "Butter", "graph_name": "Butter", "amount_g": 50}], "detailed_steps": []}
        recipe, _ = S.validate_recipe(ctx, recipe)
        item = recipe["ingredients"][0]
        self.assertEqual(item["availability"], "substitute")
        self.assertEqual(item["substitute"]["ingredient"], "Olive oil")
        self.assertEqual(item["deduct"][0]["amount"], 40.0)  # ratio 0.8


@override_settings(OPENAI_API_KEY="test-key")
class AIPipelineTests(GraphTestCase):
    def setUp(self):
        super().setUp()
        self.add_product("Pasta", 500, "g", 60)
        self.friend = self.add_friend_with_nut_allergy()

    @patch("inventory.ai.repair_recipe")
    @patch("inventory.ai.generate_recipes")
    def test_ai_recipe_with_allergen_is_repaired_by_ai(self, mock_generate, mock_repair):
        mock_generate.return_value = ([pesto_recipe()], {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15})
        fixed = pesto_recipe()
        fixed["ingredients"][1] = {"name": "Sunflower seeds", "graph_name": "Sunflower seeds", "amount": "30 g", "amount_g": 30, "optional": False}
        mock_repair.return_value = (fixed, None)
        response = self.client.post("/recipes/generate/", {"people": [S.self_pid(self.user.id), self.friend["pid"]]}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["mode"], "ai")
        recipe = response.data["recipes"][0]
        self.assertEqual(recipe["graph"]["status"], "fixed")
        self.assertIn("Pine nuts", mock_repair.call_args[0][1])  # the explanation names the graph path
        self.assertTrue(recipe["graph"]["fixes"])

    @patch("inventory.ai.repair_recipe", side_effect=RuntimeError("down"))
    @patch("inventory.ai.generate_recipes")
    def test_repair_failure_falls_back_to_graph_substitution(self, mock_generate, _repair):
        mock_generate.return_value = ([pesto_recipe()], None)
        response = self.client.post("/recipes/generate/", {"people": [S.self_pid(self.user.id), self.friend["pid"]]}, format="json")
        recipe = response.data["recipes"][0]
        self.assertEqual(recipe["graph"]["status"], "fixed")
        self.assertNotIn("Pine nuts", [i["graph_name"] for i in recipe["ingredients"]])

    @patch("inventory.ai.generate_recipes", side_effect=RuntimeError("openai is down"))
    def test_openai_error_falls_back_to_offline(self, _generate):
        response = self.client.post("/recipes/generate/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["mode"], "offline")
        self.assertEqual(response.data["notice"], "ai_failed")
        self.assertTrue(response.data["recipes"])


@override_settings(OPENAI_API_KEY="")
class OfflineTests(GraphTestCase):
    def test_offline_recommendations_without_key(self):
        self.add_product("Шпинат", 200, "g", 1)
        self.add_product("Eggs", 6, "pcs", 2)
        self.add_product("Feta", 150, "g", 3)
        with patch("inventory.ai.generate_recipes") as mock_generate:
            response = self.client.post("/recipes/generate/", {"lang": "en"}, format="json")
            mock_generate.assert_not_called()
        self.assertEqual(response.data["mode"], "offline")
        self.assertEqual(response.data["notice"], "no_key")
        recipes = response.data["recipes"]
        self.assertEqual(len(recipes), 4)
        self.assertIn("Spinach and feta scrambled eggs", [r["title"] for r in recipes])
        self.assertTrue(all(r["graph"]["status"] != "blocked" for r in recipes))
        self.assertTrue(recipes[0]["graph"]["paths"])

    def test_offline_never_returns_unsafe_recipe(self):
        self.add_product("Pasta", 500, "g", 60)
        self.add_product("Parmesan", 100, "g", 20)
        friend = self.add_friend_with_nut_allergy()
        response = self.client.post("/recipes/generate/", {"people": [friend["pid"]], "wish": "pesto"}, format="json")
        for recipe in response.data["recipes"]:
            names = {i["graph_name"] for i in recipe["ingredients"]}
            self.assertFalse(names & {"Pine nuts", "Walnuts", "Almonds", "Hazelnuts", "Pesto"})


def ai_recipe(title, minutes):
    return {
        "title": title, "short_description": "", "cook_time_minutes": minutes, "fridge_life_days": 2,
        "difficulty": "easy", "servings": 2,
        "ingredients": [{"name": "Pasta", "graph_name": "Pasta", "amount": "200 g", "amount_g": 200, "optional": False}],
        "detailed_steps": ["Cook."],
    }


class FilterTests(GraphTestCase):
    def setUp(self):
        super().setUp()
        for name, qty, unit, days in [("Eggs", 10, "pcs", 3), ("Milk", 1, "l", 2), ("Potato", 2, "kg", 30),
                                      ("Chicken breast", 600, "g", 2), ("Rice", 1, "kg", 200), ("Pasta", 500, "g", 200)]:
            self.add_product(name, qty, unit, days)

    def test_seed_has_enough_recipes_per_meal(self):
        rows = store.run("MATCH (r:Recipe)-[:SUITS]->(m:MealType) WHERE r.owner_id IS NULL RETURN m.name AS meal, count(r) AS n")
        counts = {r["meal"]: r["n"] for r in rows}
        for meal in ("breakfast", "lunch", "dinner"):
            self.assertGreaterEqual(counts.get(meal, 0), 12, meal)

    @override_settings(OPENAI_API_KEY="")
    def test_offline_time_range_and_meal_are_hard_filters(self):
        data = self.client.post("/recipes/generate/", {"time": "20-40", "meal": "dinner"}, format="json").data
        self.assertEqual(len(data["recipes"]), 4)
        for recipe in data["recipes"]:
            self.assertTrue(20 <= recipe["cook_time_minutes"] <= 40, recipe["title"])
            self.assertIn("dinner", recipe["meals"])
        breakfast = self.client.post("/recipes/generate/", {"time": "0-20", "meal": "breakfast"}, format="json").data
        for recipe in breakfast["recipes"]:
            self.assertLessEqual(recipe["cook_time_minutes"], 20)
            self.assertIn("breakfast", recipe["meals"])
        long = self.client.post("/recipes/generate/", {"time": "60-120"}, format="json").data
        self.assertTrue(all(60 <= r["cook_time_minutes"] <= 120 for r in long["recipes"]))

    @override_settings(OPENAI_API_KEY="")
    def test_suggest_again_never_repeats_the_series(self):
        shown = []
        for _ in range(3):
            data = self.client.post("/recipes/generate/", {"meal": "breakfast", "exclude": shown}, format="json").data
            titles = [r["title"] for r in data["recipes"]]
            self.assertFalse(set(titles) & set(shown))
            shown += titles
        self.assertEqual(len(shown), len(set(shown)))

    @override_settings(OPENAI_API_KEY="")
    def test_fewer_than_four_is_reported(self):
        data = self.client.post("/recipes/generate/", {"time": "0-20", "meal": "lunch"}, format="json").data
        self.assertTrue(all(r["cook_time_minutes"] <= 20 and "lunch" in r["meals"] for r in data["recipes"]))
        self.assertEqual(data["fewer"], len(data["recipes"]) < 4)

    @override_settings(OPENAI_API_KEY="test-key")
    @patch("inventory.ai.generate_recipes")
    def test_ai_recipes_outside_the_range_are_dropped_and_retried(self, mock_generate):
        mock_generate.side_effect = [
            ([ai_recipe("Quick pasta", 25), ai_recipe("Slow ragu", 120), ai_recipe("Pasta salad", 30)], None),
            ([ai_recipe("Pasta bake", 35)], None),
        ]
        data = self.client.post("/recipes/generate/", {"time": "20-40", "meal": "dinner", "exclude": ["Old dish"]}, format="json").data
        self.assertEqual(mock_generate.call_count, 2)
        first_prompt = mock_generate.call_args_list[0][0][0]
        self.assertIn("must be 20-40 minutes", first_prompt)
        self.assertIn("MEAL (hard requirement): DINNER", first_prompt)
        self.assertIn("Old dish", first_prompt)
        self.assertEqual(mock_generate.call_args_list[0][1]["count"], 3)  # + 1 graph classic
        retry_prompt = mock_generate.call_args_list[1][0][0]
        self.assertIn("Slow ragu (120 min)", retry_prompt)
        titles = [r["title"] for r in data["recipes"]]
        self.assertEqual(len(titles), 4)
        self.assertNotIn("Slow ragu", titles)
        self.assertEqual(titles[:3], ["Quick pasta", "Pasta salad", "Pasta bake"])
        self.assertEqual(data["recipes"][3]["source"], "seed")
        self.assertTrue(all(20 <= r["cook_time_minutes"] <= 40 for r in data["recipes"]))
        self.assertEqual(data["recipes"][0]["meals"], ["dinner"])

    @override_settings(OPENAI_API_KEY="test-key")
    @patch("inventory.ai.generate_recipes")
    def test_near_duplicates_and_breakfast_dishes_for_dinner_are_dropped(self, mock_generate):
        mock_generate.side_effect = [
            ([ai_recipe("Яичница со шпинатом", 15), ai_recipe("Курица с рисом", 30), ai_recipe("Паста с курицей", 25)], None),
            ([ai_recipe("Рагу из курицы", 35), ai_recipe("Суп с курицей", 30)], None),
        ]
        data = self.client.post("/recipes/generate/", {"meal": "dinner", "exclude": ["Курица с чесноком и рисом", "Паста c курицей"], "lang": "ru"}, format="json").data
        titles = [r["title"] for r in data["recipes"]]
        self.assertNotIn("Яичница со шпинатом", titles)
        self.assertNotIn("Паста с курицей", titles)  # same dish as one already shown
        self.assertIn("a breakfast dish", mock_generate.call_args_list[1][0][0])
        self.assertTrue({"Курица с рисом", "Рагу из курицы", "Суп с курицей"} & set(titles))
        self.assertTrue(S.similar_titles("Яичница с шпинатом и фетой", "Яичница со шпинатом и фетой"))
        self.assertFalse(S.similar_titles("Chicken soup", "Chicken curry"))

    @override_settings(OPENAI_API_KEY="")
    def test_saved_ai_recipe_gets_the_meal_tag(self):
        recipe = {**ai_recipe("Morning pasta", 15), "source": "ai", "meals": ["breakfast"]}
        rid = self.client.post("/recipes/save/", {"recipe": recipe}, format="json").data["rid"]
        row = S.recipe_by_rid(self.user.id, rid)
        self.assertEqual(row["meals"], ["breakfast"])
        self.assertEqual(row["fridge_life_days"], 2)


@override_settings(OPENAI_API_KEY="")
class ServingsTests(GraphTestCase):
    def test_scaling_updates_amounts_and_at_home_status_without_ai(self):
        self.add_product("Eggs", 4, "pcs", 5)
        self.add_product("Spinach", 400, "g", 5)
        recipe = self.client.post("/recipes/repeat/", {"rid": "seed:spinach_scramble"}, format="json").data
        self.assertEqual(recipe["servings"], 2)
        eggs = next(i for i in recipe["ingredients"] if i["graph_name"] == "Eggs")
        self.assertEqual((eggs["availability"], eggs["piece_g"]), ("have", 55))
        with patch("inventory.ai.generate_recipes") as mock_generate:
            bigger = self.client.post("/recipes/scale/", {"recipe": recipe, "servings": 6}, format="json").data
            mock_generate.assert_not_called()
        eggs = next(i for i in bigger["ingredients"] if i["graph_name"] == "Eggs")
        self.assertEqual(eggs["amount_g"], 660)
        self.assertEqual(eggs["availability"], "low")  # 4 eggs at home, 12 needed
        self.assertEqual(bigger["cook_time_minutes"], recipe["cook_time_minutes"])
        self.assertEqual(bigger["nutrition_per_serving"], recipe["nutrition_per_serving"])
        spinach = next(i for i in bigger["ingredients"] if i["graph_name"] == "Spinach")
        self.assertEqual(spinach["deduct"][0]["amount"], 400)  # takes all there is
        # scaling back from the base values does not accumulate rounding
        back = self.client.post("/recipes/scale/", {"recipe": bigger, "servings": 2}, format="json").data
        self.assertEqual(next(i for i in back["ingredients"] if i["graph_name"] == "Eggs")["amount_g"], 220)
        one = self.client.post("/recipes/scale/", {"recipe": back, "servings": 1}, format="json").data
        eggs = next(i for i in one["ingredients"] if i["graph_name"] == "Eggs")
        self.assertEqual((eggs["amount_g"], eggs["availability"], eggs["deduct"][0]["amount"]), (110, "have", 2))
        self.assertEqual(self.client.post("/recipes/scale/", {"recipe": one, "servings": 21}, format="json").status_code, 400)

    def test_fixed_recipe_stays_fixed_after_scaling(self):
        self.add_product("Sunflower seeds", 100, "g", 30)
        friend = self.add_friend_with_nut_allergy()
        pids = [S.self_pid(self.user.id), friend["pid"]]
        recipe = self.client.post("/recipes/repeat/", {"rid": "seed:pesto_pasta", "people": pids}, format="json").data
        self.assertEqual(recipe["graph"]["status"], "fixed")
        scaled = self.client.post("/recipes/scale/", {"recipe": recipe, "servings": 4, "people": pids}, format="json").data
        self.assertEqual(scaled["graph"]["status"], "fixed")
        self.assertTrue(scaled["graph"]["fixes"])
        self.assertNotIn("Pine nuts", [i["graph_name"] for i in scaled["ingredients"]])


@override_settings(OPENAI_API_KEY="")
class CookedItTests(GraphTestCase):
    def test_cooking_deducts_products_and_remembers(self):
        pasta = self.add_product("Pasta", 500, "g", 60)
        eggs = self.add_product("Eggs", 2, "pcs", 2)
        recipe = {"title": "Quick carbonara", "rid": None, "source": "ai", "ingredients": [
            {"name": "Pasta", "graph_name": "Pasta", "amount_g": 200},
            {"name": "Eggs", "graph_name": "Eggs", "amount_g": 110},
        ], "detailed_steps": ["Cook."]}
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post("/recipes/cook/", {
                "recipe": recipe,
                "deductions": [{"product_id": pasta.id, "amount": 200}, {"product_id": eggs.id, "amount": 2}],
                "stars": 5,
            }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        pasta.refresh_from_db()
        eggs.refresh_from_db()
        self.assertEqual(pasta.quantity, Decimal("300"))
        self.assertEqual(eggs.quantity, Decimal("0"))
        self.assertEqual(eggs.status, "used")

        mine = self.client.get("/recipes/mine/").data
        self.assertEqual(mine[0]["title"], "Quick carbonara")
        self.assertEqual(mine[0]["times_cooked"], 1)
        self.assertEqual(mine[0]["stars"], 5)
        # the graph remembers: next context lists it as recently cooked and liked
        ctx = S.build_context(self.user, [S.self_pid(self.user.id)])
        self.assertIn("Quick carbonara", S.context_summary(ctx)["recently_cooked"])
        self.assertIn("Quick carbonara", S.context_summary(ctx)["liked"])
        # used-up eggs are no longer "at home"
        self.assertNotIn("Eggs", ctx["kitchen"].by_ingredient)

    def test_save_and_reject_are_remembered(self):
        rid = self.client.post("/recipes/save/", {"recipe": {"rid": "seed:borsch"}}, format="json").data["rid"]
        self.assertEqual(rid, "seed:borsch")
        self.client.post("/recipes/reject/", {"recipe": {"rid": "seed:olivier"}}, format="json")
        ctx = S.build_context(self.user, [S.self_pid(self.user.id)])
        self.assertIn("Olivier salad", [r["title"] for r in ctx["rejected"]])
        self.assertTrue(any(r["rid"] == "seed:borsch" and r["saved"] for r in self.client.get("/recipes/mine/").data))


class AuthAndIsolationTests(GraphTestCase):
    def test_graph_endpoints_require_jwt(self):
        self.client.force_authenticate(user=None)
        for method, url in [("post", "/recipes/generate/"), ("post", "/recipes/cook/"), ("get", "/people/"),
                            ("get", "/recipes/mine/"), ("get", "/graph/stats/")]:
            self.assertEqual(getattr(self.client, method)(url).status_code, status.HTTP_401_UNAUTHORIZED, url)

    def test_users_do_not_see_each_others_graph_data(self):
        friend = self.add_friend_with_nut_allergy()
        rid = S.upsert_user_recipe(self.user.id, {"title": "Secret soup", "ingredients": [], "detailed_steps": []})
        other = User.objects.create_user(username="other", password="password123")
        self.client.force_authenticate(user=other)
        people = self.client.get("/people/").data
        self.assertEqual([p["name"] for p in people], ["other"])
        self.assertEqual(self.client.put(f"/people/{friend['pid']}/", {"name": "x"}, format="json").status_code, 404)
        self.assertEqual(self.client.post("/recipes/rate/", {"rid": rid, "stars": 1}, format="json").status_code, 400)
        self.assertEqual(self.client.get("/recipes/mine/").data, [])
        self.assertEqual(self.client.post("/recipes/repeat/", {"rid": rid}, format="json").status_code, 400)

    def test_people_crud_and_legacy_profile_migration(self):
        reset_user_graph()
        UserProfile.objects.update_or_create(user=self.user, defaults={"allergies": "peanuts, shrimp", "diet": "vegetarian"})
        me = self.client.get("/people/").data[0]
        self.assertEqual(sorted(me["allergies"]), ["Crustaceans", "Peanuts"])
        self.assertEqual(me["diets"], ["Vegetarian"])
        created = self.client.post("/people/", {"name": "Dana", "allergies": ["Milk"], "diets": ["Halal"], "dislikes": ["лук"]}, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["person"]["dislikes"], ["Onion"])
        pid = created.data["person"]["pid"]
        self.assertEqual(self.client.delete(f"/people/{pid}/").status_code, 204)
        self.assertEqual(len(self.client.get("/people/").data), 1)


class QuickAddTests(GraphTestCase):
    def test_rule_parser_handles_ru_and_en(self):
        from .quick_add import parse_text_rules

        drafts = parse_text_rules("2 кг картошки, молоко, 6 eggs, курица 800г и 1.5 л кефира")
        self.assertEqual(
            [(d["name"], d["quantity"], d["unit"]) for d in drafts],
            [("картошки", 2.0, "kg"), ("молоко", None, "none"), ("eggs", 6.0, "pcs"),
             ("курица", 800.0, "g"), ("кефира", 1.5, "l")],
        )

    @override_settings(OPENAI_API_KEY="")
    def test_parse_without_key_uses_rules_and_graph_names(self):
        response = self.client.post("/products/parse/", {"text": "2 кг картошки, 6 eggs"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["mode"], "rules")
        first, second = response.data["items"]
        self.assertEqual((first["name"], first["ingredient"]), ("Картофель", "Potato"))
        self.assertEqual((second["name"], second["ingredient"], second["unit"]), ("Eggs", "Eggs", "pcs"))

    @override_settings(OPENAI_API_KEY="")
    def test_bulk_creates_products_and_syncs_graph(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post("/products/bulk/", {"items": [
                {"name": "Spinach", "quantity": 200, "unit": "g", "expiration_date": str(date.today() + timedelta(days=2))},
                {"name": "Rice", "quantity": 1, "unit": "kg"},
            ]}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(Product.objects.filter(user=self.user).count(), 2)
        self.assertTrue(Product.objects.get(name="Rice").expiration_date_is_estimated)
        kitchen = S.Kitchen(self.user.id)
        self.assertIn("Spinach", kitchen.by_ingredient)

    def test_photo_requires_key(self):
        with override_settings(OPENAI_API_KEY=""):
            from django.core.files.uploadedfile import SimpleUploadedFile

            image = SimpleUploadedFile("r.png", b"\x89PNG fake", content_type="image/png")
            response = self.client.post("/products/parse-photo/", {"image": image}, format="multipart")
        self.assertEqual(response.status_code, 400)


@override_settings(OPENAI_API_KEY="")
class ShoppingTests(GraphTestCase):
    def test_unlock_suggestions_respect_allergies(self):
        for name in ["Pasta", "Parmesan", "Olive oil", "Garlic", "Eggs"]:
            self.add_product(name, 300, "g", 30)
        friend = self.add_friend_with_nut_allergy()
        me = S.self_pid(self.user.id)
        alone = self.client.get(f"/shopping/unlock/?people={me}").data
        self.assertTrue(alone["items"])
        with_friend = self.client.get(f"/shopping/unlock/?people={me},{friend['pid']}").data
        suggested = {i["ingredient"] for i in with_friend["items"]}
        self.assertFalse(suggested & {"Pine nuts", "Walnuts", "Almonds", "Hazelnuts", "Pesto"})
        for item in with_friend["items"]:
            self.assertNotIn("Pasta with basil pesto", item["unlocks"])

    def test_missing_ingredients_to_list_and_bought_to_inventory(self):
        recipe = {"title": "Soup", "ingredients": [
            {"name": "Beetroot", "availability": "buy", "amount_g": 300},
            {"name": "Salt", "availability": "staple", "amount_g": 5},
            {"name": "Carrot", "availability": "low", "amount_g": 200, "have_g": 50},
        ]}
        added = self.client.post("/shopping/from-recipe/", {"recipe": recipe}, format="json").data
        self.assertEqual([(a["name"], a["quantity"], a["unit"]) for a in added], [("Beetroot", "300.00", "g"), ("Carrot", "150.00", "g")])
        again = self.client.post("/shopping/from-recipe/", {"recipe": recipe}, format="json").data
        self.assertEqual(again, [])
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(f"/shopping/{added[0]['id']}/bought/", {}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Product.objects.filter(user=self.user, name="Beetroot").exists())
        listed = self.client.get("/shopping/").data
        self.assertEqual([(i["name"], i["bought"]) for i in listed], [("Carrot", False), ("Beetroot", True)])
        self.assertIn("Beetroot", S.Kitchen(self.user.id).by_ingredient)
        # a ticked line cannot be bought twice; "clear bought" removes it
        self.assertEqual(self.client.post(f"/shopping/{added[0]['id']}/bought/", {}, format="json").status_code, 404)
        self.assertEqual(self.client.post("/shopping/clear-bought/", {}, format="json").data["deleted"], 1)
        self.assertEqual([i["name"] for i in self.client.get("/shopping/").data], ["Carrot"])

    def test_add_any_item_by_text_and_dedupe(self):
        data = self.client.post("/shopping/add-text/", {"text": "молоко 1 л, 10 яиц", "lang": "ru"}, format="json").data
        got = {(i["name"], i["quantity"], i["unit"]) for i in data["items"]}
        self.assertIn(("Молоко", "1.00", "l"), got)
        self.assertIn(("Яйцо", "10.00", "pcs"), got)
        # adding the same product again (inventory "Add to shopping list") keeps one line
        first = self.client.post("/shopping/", {"name": "молоко", "unit": "none"}, format="json")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(len(self.client.get("/shopping/").data), 2)

    def test_bought_all_moves_open_items_and_clears_list(self):
        a = self.client.post("/shopping/", {"name": "Rice", "unit": "kg", "quantity": 1}, format="json").data
        self.client.post("/shopping/", {"name": "Lemon", "unit": "pcs", "quantity": 2}, format="json")
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(f"/shopping/{a['id']}/bought/", {}, format="json")
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post("/shopping/bought-all/", {}, format="json")
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(self.client.get("/shopping/").data, [])
        self.assertEqual(Product.objects.filter(user=self.user, name="Rice").count(), 1)  # not added twice
        lemon = Product.objects.get(user=self.user, name="Lemon")
        self.assertEqual(lemon.quantity, Decimal("2"))
        self.assertIsNotNone(lemon.expiration_date)

    def test_shopping_is_private(self):
        item = self.client.post("/shopping/", {"name": "Milk", "unit": "l", "quantity": 1}, format="json").data
        other = User.objects.create_user(username="other2", password="password123")
        self.client.force_authenticate(user=other)
        self.assertEqual(self.client.get("/shopping/").data, [])
        self.assertEqual(self.client.post(f"/shopping/{item['id']}/bought/", {}, format="json").status_code, 404)


class UseTodayTests(GraphTestCase):
    def test_use_today_lists_urgent_products_and_ideas(self):
        self.add_product("Spinach", 200, "g", 1)
        self.add_product("Eggs", 6, "pcs", 0)
        self.add_product("Feta", 150, "g", 5)
        self.add_product("Rice", 1, "kg", 100)
        data = self.client.get("/today/").data
        self.assertEqual([i["name"] for i in data["items"]], ["Eggs", "Spinach"])
        self.assertTrue(data["ideas"])
        self.assertTrue(all(r["cook_time_minutes"] <= 30 for r in data["ideas"]))


@override_settings(OPENAI_API_KEY="")
class PlanTests(GraphTestCase):
    def setUp(self):
        super().setUp()
        self.spinach = self.add_product("Spinach", 300, "g", 0)  # good today only
        self.eggs = self.add_product("Eggs", 6, "pcs", 4)
        self.add_product("Feta", 150, "g", 2)
        self.chicken = self.add_product("Chicken breast", 600, "g", 1)
        self.add_product("Pasta", 500, "g", 90)
        self.add_product("Potatoes", 2, "kg", 30)
        self.add_product("Rice", 1, "kg", 200)
        self.add_product("Onion", 4, "pcs", 30)
        self.add_product("Carrot", 4, "pcs", 20)
        self.add_product("Milk", 1, "l", 3)

    def post(self, **data):
        response = self.client.post("/recipes/plan/", data, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def assert_plan_is_sound(self, data):
        products = {p.id: p for p in Product.objects.filter(user=self.user)}
        taken = {}
        for dish in data["dishes"]:
            plan = dish["plan"]
            # storage: never eaten after cook_day + fridge_life_days
            for cover in plan["covers"]:
                self.assertGreaterEqual(cover["day"], plan["cook_day"])
                self.assertLessEqual(cover["day"], plan["cook_day"] + plan["fridge_life_days"], dish["title"])
                self.assertIn(cover["meal"], dish["meals"])
            self.assertEqual(plan["keeps_until"], plan["cook_day"] + plan["fridge_life_days"])
            self.assertEqual(dish["servings"], plan["servings"])
            for item in dish["ingredients"]:
                for d in item.get("deduct") or []:
                    product = products[d["product_id"]]
                    # no product is used on a day after it expires (Day 1 = today)
                    left = (product.expiration_date - date.today()).days
                    self.assertGreaterEqual(left, plan["cook_day"] - 1, f"{product.name} on day {plan['cook_day']}")
                    if d["amount"] is not None:
                        taken[product.id] = taken.get(product.id, 0) + float(d["amount"])
        # two dishes never take more of a product than there is
        for pid, amount in taken.items():
            self.assertLessEqual(amount, float(products[pid].quantity) + 1e-6, products[pid].name)
        titles = [d["title"] for d in data["dishes"]]
        self.assertEqual(len(titles), len(set(titles)))

    def test_daily_plan_lunch_and_dinner(self):
        data = self.post(days=3, meals=["lunch", "dinner"], mode="daily")
        self.assertEqual(data["mode"], "offline")
        self.assertEqual(len(data["dishes"]), 6)
        self.assertEqual(data["empty"], [])
        self.assertEqual([len(d["meals"]) for d in data["days"]], [2, 2, 2])
        self.assert_plan_is_sound(data)
        for dish in data["dishes"]:
            self.assertEqual(len(dish["plan"]["covers"]), 1)
            self.assertEqual(dish["plan"]["covers"][0]["day"], dish["plan"]["cook_day"])
        # the products that expire first go into Day 1
        day1 = [d for d in data["dishes"] if d["plan"]["cook_day"] == 1]
        used_day1 = {i["graph_name"] for d in day1 for i in d["ingredients"] if i.get("deduct")}
        self.assertTrue(used_day1 & {"Spinach", "Chicken breast"})
        self.assertIsInstance(data["shopping"], list)

    def test_batch_plan_respects_fridge_life_and_scales_portions(self):
        friend = self.add_friend_with_nut_allergy()
        pids = [S.self_pid(self.user.id), friend["pid"]]
        data = self.post(days=3, meals=["lunch", "dinner"], mode="batch", people=pids)
        self.assert_plan_is_sound(data)
        self.assertLess(len(data["dishes"]), 6)  # cooking once covers several meals
        covered = sorted((c["day"], c["meal"]) for d in data["dishes"] for c in d["plan"]["covers"])
        self.assertEqual(covered, sorted((d, m) for d in (1, 2, 3) for m in ("lunch", "dinner")))
        for dish in data["dishes"]:
            self.assertEqual(dish["servings"], 2 * len(dish["plan"]["covers"]))
            names = {i["graph_name"] for i in dish["ingredients"]}
            self.assertFalse(names & {"Pine nuts", "Walnuts", "Almonds", "Hazelnuts", "Pesto"})
            days = [c["day"] for c in dish["plan"]["covers"]]
            for day in set(days):  # never the same dish twice in one day
                self.assertEqual(days.count(day), 1)
        self.assertTrue(any(len(d["plan"]["covers"]) > 1 for d in data["dishes"]))

    def test_breakfast_only_plan_uses_breakfast_dishes(self):
        data = self.post(days=3, meals=["breakfast"], mode="daily")
        self.assertEqual(len(data["dishes"]), 3)
        for dish in data["dishes"]:
            self.assertIn("breakfast", dish["meals"])
        self.assert_plan_is_sound(data)

    def test_new_plan_does_not_repeat_dishes(self):
        first = self.post(days=3, meals=["lunch", "dinner"], mode="daily")
        titles = [d["title"] for d in first["dishes"]]
        second = self.post(days=3, meals=["lunch", "dinner"], mode="daily", exclude=titles)
        self.assertFalse({d["title"] for d in second["dishes"]} & set(titles))
        self.assert_plan_is_sound(second)

    def test_replace_one_dish(self):
        data = self.post(days=3, meals=["lunch", "dinner"], mode="batch")
        old = data["dishes"][0]
        new = self.post(days=3, meals=["lunch", "dinner"], mode="batch", dishes=data["dishes"], replace=0)
        titles = [d["title"] for d in new["dishes"]]
        self.assertNotIn(old["title"], titles)
        self.assertEqual(len(new["dishes"]), len(data["dishes"]))
        self.assertEqual(set(titles) - {d["title"] for d in data["dishes"]}, set(titles) - {d["title"] for d in data["dishes"][1:]})
        replaced = next(d for d in new["dishes"] if d["title"] not in {x["title"] for x in data["dishes"]})
        self.assertEqual(replaced["plan"]["covers"], old["plan"]["covers"])
        self.assert_plan_is_sound(new)

    @override_settings(OPENAI_API_KEY="test-key")
    @patch("inventory.ai.generate_recipes")
    def test_ai_plan_ideas_are_checked_and_fridge_life_is_capped(self, mock_generate):
        omelette = {**ai_recipe("Spinach omelette", 15), "fridge_life_days": 3}
        omelette["ingredients"] = [{"name": "Spinach", "graph_name": "Spinach", "amount": "100 g", "amount_g": 100, "optional": False},
                                   {"name": "Eggs", "graph_name": "Eggs", "amount": "2", "amount_g": 110, "optional": False}]
        nutty = {**ai_recipe("Walnut chicken", 40), "fridge_life_days": 3}
        nutty["ingredients"] = [{"name": "Walnuts", "graph_name": "Walnuts", "amount": "50 g", "amount_g": 50, "optional": False}]
        mock_generate.return_value = ([omelette, nutty, ai_recipe("Chicken pasta bake", 50)], None)
        friend = self.add_friend_with_nut_allergy()
        with patch("inventory.ai.repair_recipe", side_effect=RuntimeError("down")):
            data = self.post(days=3, meals=["lunch", "dinner"], mode="batch",
                             people=[S.self_pid(self.user.id), friend["pid"]])
        self.assertEqual(data["mode"], "ai")
        self.assertIn("Batch cooking", mock_generate.call_args[0][0])
        self.assert_plan_is_sound(data)
        for dish in data["dishes"]:
            self.assertNotIn("Walnuts", {i["graph_name"] for i in dish["ingredients"]})
            if dish["title"] == "Spinach omelette":
                self.assertEqual(dish["plan"]["fridge_life_days"], 1)
                self.assertLessEqual(max(c["day"] for c in dish["plan"]["covers"]), dish["plan"]["cook_day"] + 1)

    def test_plan_shopping_list_goes_to_the_list(self):
        data = self.post(days=3, meals=["lunch", "dinner"], mode="daily")
        items = [{"name": s["name"], "amount_g": s["amount_g"], "note": "plan"} for s in data["shopping"]]
        added = self.client.post("/shopping/add-items/", {"items": items}, format="json").data
        self.assertEqual(len(added), len({i["name"].lower() for i in items}))
