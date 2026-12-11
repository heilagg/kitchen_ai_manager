from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    diet = models.CharField(max_length=100, blank=True)
    allergies = models.TextField(blank=True)

    def __str__(self):
        return self.user.username


class Product(models.Model):
    STATUS_CHOICES = [
        ("active", "active"),
        ("used", "used"),
        ("expired", "expired"),
    ]

    UNIT_CHOICES = [
        ("g", "g"),
        ("kg", "kg"),
        ("ml", "ml"),
        ("l", "l"),
        ("pcs", "pcs"),
        ("none", "none"),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="products")
    name = models.CharField(max_length=100)
    quantity = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    unit = models.CharField(max_length=20, choices=UNIT_CHOICES, default="none")
    expiration_date = models.DateField(null=True, blank=True, db_index=True)
    expiration_date_is_estimated = models.BooleanField(default=False)
    expiration_note = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active", db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["expiration_date", "name"]

    def __str__(self):
        unit = "" if self.unit == "none" else self.unit
        amount = f"{self.quantity:g} {unit}".strip() if self.quantity else "no amount"
        return f"{self.name} ({amount})"


class Recipe(models.Model):
    title = models.CharField(max_length=150)
    instructions = models.TextField()

    def __str__(self):
        return self.title


class Ingredient(models.Model):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="ingredients")
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class RecipeRecommendation(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="recipe_recommendations")
    recipe_title = models.CharField(max_length=150)
    used_expiring_products_count = models.PositiveIntegerField(default=0)
    was_selected = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.recipe_title


class Notification(models.Model):
    TYPE_CHOICES = [
        ("expiration", "expiration"),
        ("info", "info"),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="notifications")
    type = models.CharField(max_length=30, choices=TYPE_CHOICES, default="expiration")
    was_seen = models.BooleanField(default=False)
    product_used_after_alert = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.type}: {self.product.name}"


class AIUsageLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="ai_usage_logs")
    feature_name = models.CharField(max_length=100)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    total_tokens = models.PositiveIntegerField(default=0)
    estimated_cost = models.DecimalField(max_digits=10, decimal_places=6, default=0)
    created_at = models.DateTimeField(auto_now_add=True)


class AdminActionLog(models.Model):
    ACTION_CHOICES = [
        ("activate_user", "activate_user"),
        ("deactivate_user", "deactivate_user"),
    ]

    actor = models.ForeignKey(User, on_delete=models.CASCADE, related_name="admin_actions_performed")
    action = models.CharField(max_length=30, choices=ACTION_CHOICES)
    target_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="admin_actions_received")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.actor.username} {self.action} {self.target_user.username}"

    def __str__(self):
        return f"{self.feature_name}: {self.total_tokens} tokens"


class ShoppingItem(models.Model):
    """Shopping list entry. Marking it bought turns it into a Product."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="shopping_items")
    name = models.CharField(max_length=100)
    quantity = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    unit = models.CharField(max_length=20, choices=Product.UNIT_CHOICES, default="none")
    note = models.CharField(max_length=150, blank=True)
    bought = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["bought", "created_at"]

    def __str__(self):
        return self.name
