from django.core.management.base import BaseCommand, CommandError

from inventory.graph import GraphUnavailable, store
from inventory.graph.seed import seed_knowledge
from inventory.graph.service import stats


class Command(BaseCommand):
    help = "Create or update the shared kitchen knowledge in the Relate store (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("--store", help="Store path (defaults to RELATE_STORE_PATH)")

    def handle(self, *args, **options):
        store.configure(options.get("store"), create=True)
        try:
            counts = seed_knowledge()
            store.flush()
        except GraphUnavailable as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f"Seeded {store.path}: {counts}"))
        self.stdout.write(f"Graph now: {stats()}")
        store.close()
