from django.core.management.base import BaseCommand

from inventory.models import Ingredient, Recipe


class Command(BaseCommand):
    help = "Adds simple recipe data for the recommendation feature."

    def handle(self, *args, **options):
        recipes = [
            {
                "title": "Vegetable Omelette",
                "instructions": "Cook eggs with milk, tomato, onion, and cheese.",
                "ingredients": ["egg", "milk", "tomato", "onion", "cheese"],
            },
            {
                "title": "Chicken Rice Bowl",
                "instructions": "Serve cooked chicken with rice, carrot, and sauce.",
                "ingredients": ["chicken", "rice", "carrot"],
            },
            {
                "title": "Fruit Yogurt Bowl",
                "instructions": "Mix yogurt with banana, apple, and honey.",
                "ingredients": ["yogurt", "banana", "apple", "honey"],
            },
            {
                "title": "Tomato Pasta",
                "instructions": "Boil pasta and mix with tomato, garlic, and cheese.",
                "ingredients": ["pasta", "tomato", "garlic", "cheese"],
            },
            {
                "title": "Simple Salad",
                "instructions": "Chop lettuce, tomato, cucumber, and onion.",
                "ingredients": ["lettuce", "tomato", "cucumber", "onion"],
            },
        ]

        for item in recipes:
            recipe, _ = Recipe.objects.get_or_create(
                title=item["title"],
                defaults={"instructions": item["instructions"]},
            )
            for ingredient in item["ingredients"]:
                Ingredient.objects.get_or_create(recipe=recipe, name=ingredient)

        self.stdout.write(self.style.SUCCESS("Recipe seed data created."))

