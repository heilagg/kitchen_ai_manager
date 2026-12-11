from django.contrib.auth.models import User
from rest_framework import serializers

from .models import Ingredient, Product, Recipe, UserProfile


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)

    class Meta:
        model = User
        fields = ["id", "username", "email", "password"]

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data["username"],
            email=validated_data.get("email", ""),
            password=validated_data["password"],
        )
        UserProfile.objects.create(user=user)
        return user


class UserProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", required=False)

    class Meta:
        model = UserProfile
        fields = ["username", "email", "diet", "allergies"]

    def update(self, instance, validated_data):
        user_data = validated_data.pop("user", {})
        if "email" in user_data:
            instance.user.email = user_data["email"]
            instance.user.save()
        return super().update(instance, validated_data)


class ProductSerializer(serializers.ModelSerializer):
    days_until_expiration = serializers.SerializerMethodField()
    expires_soon = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "quantity",
            "unit",
            "expiration_date",
            "expiration_date_is_estimated",
            "expiration_note",
            "status",
            "days_until_expiration",
            "expires_soon",
        ]
        read_only_fields = ["expiration_date_is_estimated", "expiration_note"]

    def validate_unit(self, value):
        return value or "none"

    def get_days_until_expiration(self, obj):
        from django.utils import timezone

        if not obj.expiration_date:
            return None
        return (obj.expiration_date - timezone.localdate()).days

    def get_expires_soon(self, obj):
        days = self.get_days_until_expiration(obj)
        return days is not None and days <= 3


class IngredientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ingredient
        fields = ["id", "name"]


class RecipeSerializer(serializers.ModelSerializer):
    ingredients = IngredientSerializer(many=True)
    match_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = Recipe
        fields = ["id", "title", "instructions", "ingredients", "match_count"]


class AdminUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "date_joined",
            "last_login",
            "is_active",
            "is_staff",
        ]


class AdminProductSerializer(serializers.ModelSerializer):
    owner = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "owner",
            "quantity",
            "unit",
            "expiration_date",
            "status",
            "created_at",
        ]
