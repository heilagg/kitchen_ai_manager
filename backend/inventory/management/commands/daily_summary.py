"""Morning summary per user: what to use today and quick ideas.

Prints to stdout. This is the hook for future notifications (cron + email or
push); no external service is used yet. Example cron line (07:30 every day):

    30 7 * * * cd /path/to/backend && .venv/bin/python manage.py daily_summary
"""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from inventory.graph import store
from inventory.graph.service import use_today


class Command(BaseCommand):
    help = "Print the 'use today' summary for every active user (base for future notifications)."

    def add_arguments(self, parser):
        parser.add_argument("--user", help="Only this username")

    def handle(self, *args, **options):
        store.configure()
        users = User.objects.filter(is_active=True)
        if options.get("user"):
            users = users.filter(username=options["user"])
        try:
            for user in users:
                summary = use_today(user)
                if not summary["items"]:
                    continue
                names = ", ".join(f"{i['name']} ({'today' if i['days_left'] <= 0 else 'tomorrow'})" for i in summary["items"])
                ideas = "; ".join(r["title"] for r in summary["ideas"]) or "no quick idea"
                self.stdout.write(f"{user.username}: use {names}. Ideas: {ideas}")
        finally:
            store.close()
