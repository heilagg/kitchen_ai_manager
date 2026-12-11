from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from inventory.graph import GraphUnavailable, store
from inventory.graph import queries as Q
from inventory.graph import service as S
from inventory.models import Product, UserProfile

DEMO_USERNAME = "demo"
DEMO_PASSWORD = "demo12345"

# name, quantity, unit, days until expiration
DEMO_PRODUCTS = [
    ("Spinach", 200, "g", 1),
    ("Milk 2.5%", 1, "l", 1),
    ("Eggs", 6, "pcs", 2),
    ("Feta", 150, "g", 2),
    ("Chicken breast", 500, "g", 2),
    ("Помидоры черри", 400, "g", 3),
    ("Cottage cheese", 400, "g", 4),
    ("Pasta", 500, "g", 180),
    ("Rice", 1, "kg", 300),
    ("Parmesan", 120, "g", 20),
    ("Sunflower seeds", 150, "g", 90),
    ("Olive oil", 500, "ml", 300),
    ("Potatoes", 1.5, "kg", 20),
    ("Onion", 3, "pcs", 30),
    ("Garlic", 50, "g", 40),
]

# seed recipe, days ago, stars
DEMO_HISTORY = [
    ("seed:chicken_soup", 6, 5),
    ("seed:plov", 5, 4),
    ("seed:borsch", 3, 5),
    ("seed:omelette", 1, 3),
]


class Command(BaseCommand):
    help = "Create the demo user (demo / demo12345) with products, a friend with a nut allergy and cooking history."

    def handle(self, *args, **options):
        store.configure()
        try:
            self._seed()
            store.flush()
        except GraphUnavailable as exc:
            raise CommandError(str(exc)) from exc
        finally:
            store.close()

    def _seed(self):
        today = timezone.localdate()
        user, created = User.objects.get_or_create(username=DEMO_USERNAME, defaults={"email": "demo@example.com"})
        user.set_password(DEMO_PASSWORD)
        user.is_staff = True  # lets judges open the admin dashboard too
        user.save()
        UserProfile.objects.update_or_create(user=user, defaults={"diet": "", "allergies": ""})

        # Rebuild from scratch so the command is idempotent and dates stay relative to today.
        Product.objects.filter(user=user).delete()
        store.run(Q.RESET_ONE_USER, {"uid": user.id})
        S.forget_ensured()
        S.ensure_user(user)

        for name, quantity, unit, days in DEMO_PRODUCTS:
            Product.objects.create(
                user=user, name=name, quantity=quantity, unit=unit,
                expiration_date=today + timedelta(days=days),
            )  # post_save signal mirrors each product into the graph

        S.save_person(user.id, {"name": "Aigerim", "allergies": ["Tree nuts"], "dislikes": ["Cilantro"]})
        S.save_person(user.id, {"name": "Timur", "diets": ["Halal"]})

        for rid, days_ago, stars in DEMO_HISTORY:
            S.record_cook(user.id, rid, stars=stars, people=[user.username], when=today - timedelta(days=days_ago))
        S.save(user.id, "seed:syrniki")
        # A favourite with pine nuts: "Cook again" for Aigerim (tree nut allergy) shows a graph fix.
        S.record_cook(user.id, "seed:pesto_pasta", stars=5, people=[user.username], when=today - timedelta(days=12))
        S.save(user.id, "seed:pesto_pasta")

        self.stdout.write(self.style.SUCCESS(
            f"Demo user ready: {DEMO_USERNAME} / {DEMO_PASSWORD} "
            f"({len(DEMO_PRODUCTS)} products, 2 people, {len(DEMO_HISTORY) + 1} cooked recipes)"
        ))
        self.stdout.write(f"Graph now: {S.stats()}")
