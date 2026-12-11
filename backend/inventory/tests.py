from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from rest_framework import status
from rest_framework.test import APITestCase

from .models import AdminActionLog, AIUsageLog, Product, UserProfile


class ProductPermissionScopingTests(APITestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(username="user_a", password="password123")
        self.user_b = User.objects.create_user(username="user_b", password="password123")
        self.product_b = Product.objects.create(
            user=self.user_b,
            name="Milk",
            expiration_date=date.today() + timedelta(days=5),
        )

    def test_user_cannot_retrieve_other_users_product(self):
        self.client.force_authenticate(user=self.user_a)
        response = self.client.get(f"/products/{self.product_b.id}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_user_cannot_update_other_users_product(self):
        self.client.force_authenticate(user=self.user_a)
        response = self.client.put(
            f"/products/{self.product_b.id}/",
            {"name": "Hacked", "unit": "none"},
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.product_b.refresh_from_db()
        self.assertEqual(self.product_b.name, "Milk")

    def test_user_cannot_delete_other_users_product(self):
        self.client.force_authenticate(user=self.user_a)
        response = self.client.delete(f"/products/{self.product_b.id}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(Product.objects.filter(id=self.product_b.id).exists())


class AuthTests(APITestCase):
    def test_register_creates_user_and_profile(self):
        response = self.client.post(
            "/auth/register",
            {"username": "newuser", "email": "new@example.com", "password": "password123"},
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(username="newuser")
        self.assertTrue(UserProfile.objects.filter(user=user).exists())

    def test_login_with_correct_password_succeeds(self):
        User.objects.create_user(username="loginuser", password="correct-password")
        response = self.client.post(
            "/auth/login", {"username": "loginuser", "password": "correct-password"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_login_with_incorrect_password_fails(self):
        User.objects.create_user(username="loginuser2", password="correct-password")
        response = self.client.post(
            "/auth/login", {"username": "loginuser2", "password": "wrong-password"}
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_blacklists_refresh_token(self):
        User.objects.create_user(username="logoutuser", password="password123")
        login_response = self.client.post(
            "/auth/login", {"username": "logoutuser", "password": "password123"}
        )
        refresh_token = login_response.data["refresh"]
        access_token = login_response.data["access"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        logout_response = self.client.post("/auth/logout", {"refresh": refresh_token})
        self.assertEqual(logout_response.status_code, status.HTTP_200_OK)

        refresh_response = self.client.post("/auth/refresh", {"refresh": refresh_token})
        self.assertEqual(refresh_response.status_code, status.HTTP_401_UNAUTHORIZED)


class ProductCRUDTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="crud_user", password="password123")
        self.client.force_authenticate(user=self.user)

    @patch("inventory.views.estimate_expiration_date")
    def test_creating_product_without_expiration_date_triggers_ai_estimate(self, mock_estimate):
        mock_estimate.return_value = (
            date.today() + timedelta(days=10),
            "Estimated shelf life for milk.",
            None,
        )
        response = self.client.post(
            "/products/", {"name": "Milk", "quantity": "1", "unit": "l"}
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        mock_estimate.assert_called_once_with("Milk")

        product = Product.objects.get(id=response.data["id"])
        self.assertTrue(product.expiration_date_is_estimated)
        self.assertEqual(product.expiration_note, "Estimated shelf life for milk.")

    @patch("inventory.views.estimate_expiration_date")
    def test_creating_product_with_expiration_date_skips_ai_estimate(self, mock_estimate):
        response = self.client.post(
            "/products/",
            {
                "name": "Bread",
                "unit": "pcs",
                "expiration_date": (date.today() + timedelta(days=3)).isoformat(),
            },
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        mock_estimate.assert_not_called()

    @patch("inventory.views.estimate_expiration_date")
    def test_ai_usage_logged_when_usage_returned(self, mock_estimate):
        mock_estimate.return_value = (
            date.today() + timedelta(days=10),
            "Estimated.",
            {"input_tokens": 50, "output_tokens": 20, "total_tokens": 70},
        )
        self.client.post("/products/", {"name": "Cheese", "unit": "g"})
        self.assertEqual(
            AIUsageLog.objects.filter(feature_name="expiration_estimate").count(), 1
        )


class RecipeEndpointTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="recipe_user", password="password123")
        self.client.force_authenticate(user=self.user)
        Product.objects.create(user=self.user, name="Tomato", unit="g", quantity="500")

    @patch("inventory.views.generate_recipes")
    def test_value_error_returns_400(self, mock_generate):
        mock_generate.side_effect = ValueError("OPENAI_API_KEY is not configured on the backend.")
        response = self.client.get("/recipes/")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data["detail"], "OPENAI_API_KEY is not configured on the backend."
        )

    @patch("inventory.views.generate_recipes")
    def test_generic_exception_returns_502_without_leaking_details(self, mock_generate):
        mock_generate.side_effect = RuntimeError("secret internal traceback detail")
        response = self.client.get("/recipes/")
        self.assertEqual(response.status_code, status.HTTP_502_BAD_GATEWAY)
        self.assertNotIn("secret internal traceback detail", str(response.data))
        self.assertEqual(
            response.data["detail"], "Recipe generation is temporarily unavailable."
        )

    @patch("inventory.views.generate_recipes")
    def test_successful_generation_logs_usage_from_returned_tuple(self, mock_generate):
        mock_generate.return_value = (
            [{"title": "Tomato Salad", "ingredients": []}],
            {"input_tokens": 100, "output_tokens": 40, "total_tokens": 140},
        )
        response = self.client.get("/recipes/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            AIUsageLog.objects.filter(feature_name="recipe_recommendation").count(), 1
        )


class AdminMetricsTests(APITestCase):
    def setUp(self):
        self.regular_user = User.objects.create_user(username="regular", password="password123")
        self.admin_user = User.objects.create_user(
            username="admin", password="password123", is_staff=True
        )

    def test_non_admin_gets_403(self):
        self.client.force_authenticate(user=self.regular_user)
        response = self.client.get("/admin/dashboard/metrics")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_gets_200_with_expected_keys(self):
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get("/admin/dashboard/metrics")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        expected_keys = {
            "period",
            "period_comparison",
            "users",
            "inventory",
            "food_waste",
            "recommendations",
            "notifications",
            "ai_usage",
            "ai_usage_over_time",
        }
        self.assertEqual(expected_keys, set(response.data.keys()))
        self.assertEqual(response.data["period"]["days"], 7)

    def test_admin_metrics_respects_days_param(self):
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get("/admin/dashboard/metrics", {"days": 30})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["period"]["days"], 30)

    def test_admin_metrics_rejects_invalid_days_param(self):
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get("/admin/dashboard/metrics", {"days": "not-a-number"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_admin_metrics_respects_from_to_params(self):
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get(
            "/admin/dashboard/metrics", {"from": "2026-08-01", "to": "2026-08-10"}
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["period"]["start"], "2026-08-01")
        self.assertEqual(response.data["period"]["end"], "2026-08-10")
        self.assertEqual(response.data["period"]["days"], 10)


class AdminUserManagementTests(APITestCase):
    def setUp(self):
        self.admin_user = User.objects.create_user(
            username="admin2", password="password123", is_staff=True
        )
        self.regular_user = User.objects.create_user(username="regular2", password="password123")
        self.target_user = User.objects.create_user(username="target", password="password123")

    def test_non_admin_cannot_list_users(self):
        self.client.force_authenticate(user=self.regular_user)
        response = self.client.get("/admin/users/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_can_list_and_search_users(self):
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get("/admin/users/", {"search": "target"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("results", response.data)
        usernames = [item["username"] for item in response.data["results"]]
        self.assertEqual(usernames, ["target"])

    def test_admin_can_list_and_search_products(self):
        Product.objects.create(user=self.target_user, name="Broccoli", unit="g")
        Product.objects.create(user=self.target_user, name="Carrot", unit="g")
        self.client.force_authenticate(user=self.admin_user)
        response = self.client.get("/admin/products/", {"search": "Broccoli"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        names = [item["name"] for item in response.data["results"]]
        self.assertEqual(names, ["Broccoli"])

    def test_admin_can_deactivate_and_activate_user(self):
        self.client.force_authenticate(user=self.admin_user)

        deactivate_response = self.client.post(f"/admin/users/{self.target_user.id}/deactivate/")
        self.assertEqual(deactivate_response.status_code, status.HTTP_200_OK)
        self.target_user.refresh_from_db()
        self.assertFalse(self.target_user.is_active)
        self.assertEqual(
            AdminActionLog.objects.filter(action="deactivate_user", target_user=self.target_user).count(),
            1,
        )

        activate_response = self.client.post(f"/admin/users/{self.target_user.id}/activate/")
        self.assertEqual(activate_response.status_code, status.HTTP_200_OK)
        self.target_user.refresh_from_db()
        self.assertTrue(self.target_user.is_active)
        self.assertEqual(
            AdminActionLog.objects.filter(action="activate_user", target_user=self.target_user).count(),
            1,
        )

    def test_non_admin_cannot_deactivate_user(self):
        self.client.force_authenticate(user=self.regular_user)
        response = self.client.post(f"/admin/users/{self.target_user.id}/deactivate/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
