from datetime import timedelta

from django.contrib.auth.models import User
from django.db.models import Count, Sum
from django.utils import timezone

from .models import AIUsageLog, Notification, Product, RecipeRecommendation
from .pricing import estimated_cost


def build_admin_metrics(days=7, date_from=None, date_to=None):
    today = timezone.localdate()
    now = timezone.now()
    month_start = today.replace(day=1)
    soon = today + timezone.timedelta(days=3)

    if date_from and date_to:
        period_start, period_end = date_from, date_to
        period_length = (period_end - period_start).days + 1
    else:
        period_length = days
        period_end = today
        period_start = today - timedelta(days=period_length - 1)

    previous_end = period_start - timedelta(days=1)
    previous_start = previous_end - timedelta(days=period_length - 1)

    users = User.objects.all()
    products = Product.objects.all()
    total_products = products.count()
    expired_products = products.filter(expiration_date__lt=today).count()
    expiring_soon = products.filter(
        expiration_date__isnull=False,
        expiration_date__gte=today,
        expiration_date__lte=soon,
        status="active",
    ).count()

    total_users = users.count()
    total_recommendations = RecipeRecommendation.objects.count()
    selected_recommendations = RecipeRecommendation.objects.filter(was_selected=True).count()
    expiration_alerts = Notification.objects.filter(type="expiration")
    expiration_alerts_count = expiration_alerts.count()
    products_used_after_alert = expiration_alerts.filter(product_used_after_alert=True).count()
    ai_logs = AIUsageLog.objects.all()
    ai_totals = ai_logs.aggregate(
        input_tokens=Sum("input_tokens"),
        output_tokens=Sum("output_tokens"),
        total_tokens=Sum("total_tokens"),
    )
    input_tokens = ai_totals["input_tokens"] or 0
    output_tokens = ai_totals["output_tokens"] or 0
    total_tokens = ai_totals["total_tokens"] or 0
    total_ai_requests = ai_logs.count()

    period_comparison = {
        "active_users": _period_counts(
            users, "last_login__date", period_start, period_end, previous_start, previous_end
        ),
        "new_users": _period_counts(
            users, "date_joined__date", period_start, period_end, previous_start, previous_end
        ),
        "products_added": _period_counts(
            products, "created_at__date", period_start, period_end, previous_start, previous_end
        ),
        "recommendations": _period_counts(
            RecipeRecommendation.objects.all(),
            "created_at__date",
            period_start,
            period_end,
            previous_start,
            previous_end,
        ),
        "ai_requests": _period_counts(
            ai_logs, "created_at__date", period_start, period_end, previous_start, previous_end
        ),
        "ai_tokens": _period_sum(
            ai_logs, "created_at__date", "total_tokens", period_start, period_end, previous_start, previous_end
        ),
        "expiration_alerts": _period_counts(
            expiration_alerts, "created_at__date", period_start, period_end, previous_start, previous_end
        ),
    }

    return {
        "period": {
            "days": period_length,
            "start": period_start.isoformat(),
            "end": period_end.isoformat(),
            "previous_start": previous_start.isoformat(),
            "previous_end": previous_end.isoformat(),
        },
        "period_comparison": period_comparison,
        "users": {
            "total_users": total_users,
            "active_users_last_7_days": users.filter(last_login__gte=now - timezone.timedelta(days=7)).count(),
            "new_users_this_month": users.filter(date_joined__date__gte=month_start).count(),
        },
        "inventory": {
            "total_products": total_products,
            "expiring_soon": expiring_soon,
            "expired_products": expired_products,
            "average_products_per_user": round(total_products / total_users, 1) if total_users else 0,
            "most_added_products": _top_counts(products, "name"),
        },
        "food_waste": {
            "expired_products_rate": _percent(expired_products, total_products),
            "products_saved_from_expiration": products.filter(status="used", expiration_date__gte=today).count(),
        },
        "recommendations": {
            "total_recommendations": total_recommendations,
            "recipes_using_expiring_products": RecipeRecommendation.objects.filter(
                used_expiring_products_count__gt=0
            ).count(),
            "recommendation_success_rate": _percent(selected_recommendations, total_recommendations),
            "most_recommended_recipes": _top_counts(RecipeRecommendation.objects.all(), "recipe_title", "name"),
        },
        "notifications": {
            "expiration_alerts_shown": expiration_alerts_count,
            "products_used_after_alert": products_used_after_alert,
            "alert_effectiveness_rate": _percent(products_used_after_alert, expiration_alerts_count),
        },
        "ai_usage": {
            "total_ai_requests": total_ai_requests,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
            "average_tokens_per_request": round(total_tokens / total_ai_requests, 1) if total_ai_requests else 0,
            "estimated_cost": float(estimated_cost(input_tokens, output_tokens)),
        },
        "ai_usage_over_time": list(
            ai_logs.extra(select={"day": "date(created_at)"})
            .values("day")
            .annotate(total_tokens=Sum("total_tokens"))
            .order_by("day")
        ),
    }


def _top_counts(queryset, field, output_name="name", limit=5):
    return [
        {output_name: item[field], "count": item["count"]}
        for item in queryset.values(field).annotate(count=Count("id")).order_by("-count", field)[:limit]
    ]


def _percent(part, whole):
    return round((part / whole) * 100, 1) if whole else 0


def _period_counts(queryset, date_field, start, end, previous_start, previous_end):
    current = queryset.filter(**{f"{date_field}__gte": start, f"{date_field}__lte": end}).count()
    previous = queryset.filter(
        **{f"{date_field}__gte": previous_start, f"{date_field}__lte": previous_end}
    ).count()
    return {"current": current, "previous": previous}


def _period_sum(queryset, date_field, sum_field, start, end, previous_start, previous_end):
    current = (
        queryset.filter(**{f"{date_field}__gte": start, f"{date_field}__lte": end}).aggregate(
            total=Sum(sum_field)
        )["total"]
        or 0
    )
    previous = (
        queryset.filter(
            **{f"{date_field}__gte": previous_start, f"{date_field}__lte": previous_end}
        ).aggregate(total=Sum(sum_field))["total"]
        or 0
    )
    return {"current": current, "previous": previous}
