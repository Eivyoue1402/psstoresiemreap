from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from main.models import Product, WishlistItem


class WishlistTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="wishlist@example.com",
            password="A-strong-password-123!",
        )
        self.product = Product.objects.create(
            name="Blue Cat Keychain",
            slug="blue-cat-keychain",
            price="8.50",
        )
        self.toggle_url = reverse(
            "wishlist_toggle", kwargs={"slug": self.product.slug}
        )

    def test_authenticated_user_can_add_and_remove_product(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.toggle_url, {"next": reverse("home")}
        )

        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
        self.assertTrue(
            WishlistItem.objects.filter(
                user=self.user, product=self.product
            ).exists()
        )

        response = self.client.get(reverse("wishlist"))
        self.assertContains(response, self.product.name)
        self.assertContains(response, "Remove")

        response = self.client.post(
            self.toggle_url, {"next": reverse("home")}
        )

        self.assertRedirects(response, reverse("home"), fetch_redirect_response=False)
        self.assertFalse(
            WishlistItem.objects.filter(
                user=self.user, product=self.product
            ).exists()
        )

    def test_wishlist_requires_login(self):
        response = self.client.get(reverse("wishlist"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])
        self.assertFalse(WishlistItem.objects.exists())

    def test_unauthenticated_toggle_returns_to_safe_page_after_login(self):
        response = self.client.post(
            self.toggle_url, {"next": "https://example.com"}
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])
        self.assertIn("next=%2F", response["Location"])
        self.assertFalse(WishlistItem.objects.exists())
