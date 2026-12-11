from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from inventory.models import AIUsageLog, Notification, Product, RecipeRecommendation, UserProfile
from inventory.pricing import estimated_cost


class Command(BaseCommand):
    help = "Creates realistic mock data for the admin dashboard presentation."

    def handle(self, *args, **options):
        usernames = ["admin_demo", "anna_demo", "tim_demo", "maria_demo", "alex_demo"]
        User.objects.filter(username__in=usernames).delete()

        admin = User.objects.create_superuser(
            username="admin_demo",
            email="admin@example.com",
            password="admin12345",
        )
        normal_users = [
            User.objects.create_user(username="anna_demo", email="anna@example.com", password="password123"),
            User.objects.create_user(username="tim_demo", email="tim@example.com", password="password123"),
            User.objects.create_user(username="maria_demo", email="maria@example.com", password="password123"),
            User.objects.create_user(username="alex_demo", email="alex@example.com", password="password123"),
        ]
        users = [admin, *normal_users]

        now = timezone.now()
        for index, user in enumerate(users):
            user.last_login = now - timedelta(days=index)
            user.date_joined = now - timedelta(days=index * 4)
            user.save()
            UserProfile.objects.get_or_create(user=user, defaults={"diet": "balanced", "allergies": ""})

        products = [
            ("Milk", 1, "l", 2, "active"),
            ("Eggs", 10, "pcs", 5, "active"),
            ("Chicken", 800, "g", 1, "active"),
            ("Tomatoes", 600, "g", 3, "active"),
            ("Bread", 1, "pcs", -1, "expired"),
            ("Yogurt", 500, "g", -2, "expired"),
            ("Cheese", 300, "g", 6, "active"),
            ("Apples", 1, "kg", 10, "active"),
            ("Rice", 1, "kg", 120, "active"),
            ("Pasta", 500, "g", 200, "active"),
            ("Milk", 2, "l", 4, "used"),
            ("Eggs", 6, "pcs", 2, "used"),
            ("Chicken", 1, "kg", -1, "expired"),
            ("Tomatoes", 400, "g", 1, "active"),
            ("Bread", 2, "pcs", 2, "active"),
            ("Yogurt", 250, "g", 1, "used"),
            ("Cheese", 200, "g", 8, "active"),
            ("Apples", 700, "g", 9, "active"),
            ("Rice", 2, "kg", 180, "active"),
            ("Pasta", 1, "kg", 160, "active"),
            ("Milk", 1, "l", -1, "expired"),
            ("Eggs", 12, "pcs", 7, "active"),
            ("Chicken", 500, "g", 2, "used"),
            ("Tomatoes", 800, "g", 3, "active"),
            ("Bread", 1, "pcs", 1, "active"),
            ("Yogurt", 400, "g", 2, "active"),
            ("Cheese", 250, "g", 15, "active"),
            ("Apples", 2, "kg", 12, "active"),
            ("Rice", 500, "g", 220, "active"),
            ("Pasta", 700, "g", 240, "active"),
        ]

        created_products = []
        today = timezone.localdate()
        for index, (name, quantity, unit, expires_in, status) in enumerate(products):
            product = Product.objects.create(
                user=users[index % len(users)],
                name=name,
                quantity=Decimal(str(quantity)),
                unit=unit,
                expiration_date=today + timedelta(days=expires_in),
                status=status,
            )
            product.created_at = now - timedelta(days=index % 18)
            product.save()
            created_products.append(product)

        recipe_titles = [
            "Vegetable Omelette",
            "Chicken Pasta",
            "Tomato Rice Bowl",
            "Apple Yogurt Bowl",
            "Cheese Toast",
        ]
        for index in range(18):
            RecipeRecommendation.objects.create(
                user=users[index % len(users)],
                recipe_title=recipe_titles[index % len(recipe_titles)],
                used_expiring_products_count=index % 3,
                was_selected=index % 2 == 0,
            )

        for index, product in enumerate(created_products[:12]):
            Notification.objects.create(
                user=product.user,
                product=product,
                type="expiration",
                was_seen=index % 2 == 0,
                product_used_after_alert=index % 3 == 0,
            )

        for index in range(12):
            input_tokens = 700 + index * 90
            output_tokens = 420 + index * 70
            total_tokens = input_tokens + output_tokens
            AIUsageLog.objects.create(
                user=users[index % len(users)],
                feature_name="recipe_recommendation",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=total_tokens,
                estimated_cost=estimated_cost(input_tokens, output_tokens),
            )

        self.stdout.write(self.style.SUCCESS("Admin dashboard seed data created."))
        self.stdout.write("Admin login: admin_demo / admin12345")

