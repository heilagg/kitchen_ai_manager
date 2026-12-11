"""Keep the Relate graph in step with Django products.

Graph problems never break a product save: they are logged, and
`manage.py sync_graph` repairs any drift.
"""

import logging

from django.conf import settings
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import Product

logger = logging.getLogger(__name__)


def _enabled():
    return getattr(settings, "GRAPH_SYNC_ENABLED", True)


@receiver(post_save, sender=Product)
def product_saved(sender, instance, **kwargs):
    if not _enabled():
        return

    def _sync():
        try:
            from .graph.service import ensure_user, sync_product

            ensure_user(instance.user)
            sync_product(instance)
        except Exception:
            logger.warning("Graph sync failed for product %s", instance.pk, exc_info=True)

    transaction.on_commit(_sync)


@receiver(post_delete, sender=Product)
def product_deleted(sender, instance, **kwargs):
    if not _enabled():
        return
    product_id = instance.pk

    def _delete():
        try:
            from .graph.service import delete_product

            delete_product(product_id)
        except Exception:
            logger.warning("Graph delete failed for product %s", product_id, exc_info=True)

    transaction.on_commit(_delete)
