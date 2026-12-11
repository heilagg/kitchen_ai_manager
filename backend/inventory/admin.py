from django.contrib import admin

from .models import (
    AdminActionLog,
    AIUsageLog,
    Ingredient,
    Notification,
    Product,
    Recipe,
    RecipeRecommendation,
    UserProfile,
)

admin.site.register(UserProfile)
admin.site.register(Product)
admin.site.register(Recipe)
admin.site.register(Ingredient)
admin.site.register(RecipeRecommendation)
admin.site.register(Notification)
admin.site.register(AIUsageLog)
admin.site.register(AdminActionLog)
