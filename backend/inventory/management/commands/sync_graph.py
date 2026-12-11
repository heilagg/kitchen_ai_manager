from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError

from inventory.graph import GraphUnavailable, store
from inventory.graph.service import resync_user
from inventory.models import Product


class Command(BaseCommand):
    help = "Re-sync all products from Django into the Relate graph (fixes any drift)."

    def handle(self, *args, **options):
        store.configure()
        try:
            for user in User.objects.all():
                products = list(Product.objects.filter(user=user))
                resync_user(user, products)
                self.stdout.write(f"{user.username}: {len(products)} products synced")
            store.flush()
        except GraphUnavailable as exc:
            raise CommandError(str(exc)) from exc
        finally:
            store.close()
