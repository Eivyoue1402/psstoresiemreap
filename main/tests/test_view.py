import json
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.core import mail
from django.contrib.auth import get_user_model
from django.core.files.images import ImageFile
from django.test import override_settings
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.contrib import auth

from main import forms, models
from main.models import Product, ProductImage, ProductTag


class TestPublicPages(TestCase):
    def test_home_page_works(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'home.html')
        self.assertContains(response, 'PS STORE')
        self.assertContains(response, 'images/ps-store-logo.png')
        self.assertContains(response, reverse("products", kwargs={"tag": "plushies"}))

    def test_store_categories_appear_in_requested_order(self):
        expected_categories = [
            "Plushies",
            "Accessories",
            "Keychains",
            "Stationery",
            "Gifts",
            "Blind Box",
            "Wallet",
            "Other Cute Items",
        ]

        for url in (reverse("home"), reverse("products-all")):
            response = self.client.get(url)
            self.assertEqual(
                list(response.context["tags"].values_list("name", flat=True)),
                expected_categories,
            )

    def test_about_us_page_works(self):
        response = self.client.get(reverse("aboutUs"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'aboutUs.html')
        self.assertContains(response, 'PS STORE')

    def test_contact_page_works(self):
        response = self.client.get(reverse("contact"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "Contact.html")
        self.assertContains(response, "Contact Us")

    def test_contact_form_sends_message(self):
        response = self.client.post(
            reverse("contact"),
            {"name": "Reader", "message": "Hello BookTime"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Your message has been sent successfully.")
        self.assertEqual(len(mail.outbox), 1)

    def test_signup_page_creates_and_logs_in_user(self):
        response = self.client.get(reverse("signup"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "signup.html")
        self.assertContains(response, 'name="email"')
        self.assertContains(response, reverse("login"))

        response = self.client.post(
            reverse("signup"),
            {
                "email": "reader@example.com",
                "password1": "A-strong-password-123!",
                "password2": "A-strong-password-123!",
                "next": "/products/#signup-panel",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/products/#signup-panel")
        self.assertTrue(
            get_user_model().objects.filter(email="reader@example.com").exists()
        )
        self.assertIn("_auth_user_id", self.client.session)
        self.assertEqual(len(mail.outbox), 1)

    def test_signup_preserves_get_next_and_invalid_signup_renders_errors(self):
        next_url = reverse("address_select")
        response = self.client.get(reverse("signup"), {"next": next_url})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'name="next" value="{next_url}"')

        invalid = self.client.post(
            reverse("signup"),
            {
                "email": "not-an-email",
                "password1": "short",
                "password2": "different",
                "next": next_url,
            },
        )
        self.assertEqual(invalid.status_code, 200)
        self.assertTemplateUsed(invalid, "signup.html")
        self.assertContains(invalid, "Enter a valid email address")

    def test_invalid_signup_returns_to_same_page_with_errors(self):
        response = self.client.post(
            reverse("signup"),
            {
                "email": "not-an-email",
                "password1": "short",
                "password2": "different",
                "next": "/aboutUs/#signup-panel",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/aboutUs/#signup-panel")
        response = self.client.get(response["Location"])
        self.assertContains(response, "Enter a valid email address")

    def test_login_page_authenticates_user(self):
        user = get_user_model().objects.create_user(
            email="reader@example.com",
            password="A-strong-password-123!",
        )

        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "login.html")
        self.assertContains(response, "Log in")
        self.assertContains(response, reverse("signup"))
        self.assertContains(response, reverse("login"))

        response = self.client.post(
            reverse("login"),
            {
                "username": user.email,
                "password": "A-strong-password-123!",
            },
        )

        self.assertRedirects(response, "/")
        self.assertIn("_auth_user_id", self.client.session)

    def test_products_page_lists_active_products(self):
        Product.objects.create(
            name="Available book",
            price="12.50",
            slug="available-book",
            description="A book for readers.",
        )
        Product.objects.create(
            name="Unavailable book",
            price="8.00",
            slug="unavailable-book",
            active=False,
        )

        response = self.client.get(reverse("products-all"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Available book")
        self.assertContains(response, reverse("product", args=["available-book"]))
        self.assertNotContains(response, "Unavailable book")

    def test_product_detail_page_shows_product_and_links_back(self):
        product = Product.objects.create(
            name="Available book",
            price="12.50",
            slug="available-book",
            description="A book for readers.",
        )
        tag = ProductTag.objects.create(name="Fiction", slug="fiction")
        product.tags.add(tag)

        response = self.client.get(reverse("product", args=["available-book"]))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "main/product_detail.html")
        self.assertContains(response, "A book for readers.")
        self.assertContains(response, "Fiction")
        self.assertContains(response, reverse("products-all"))

    def test_product_detail_page_hides_inactive_products(self):
        Product.objects.create(
            name="Unavailable book",
            price="8.00",
            slug="unavailable-book",
            active=False,
        )

        response = self.client.get(reverse("product", args=["unavailable-book"]))

        self.assertEqual(response.status_code, 404)

    def test_products_page_shows_product_image(self):
        with TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            product = Product.objects.create(
                name="Book with cover",
                price="12.50",
                slug="book-with-cover",
            )
            with open("main/fixtures/the-cathedral-the-bazaar.jpg", "rb") as image_file:
                ProductImage.objects.create(
                    product=product,
                    image=ImageFile(image_file, name="cover.jpg"),
                )

            response = self.client.get(reverse("products-all"))

            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'src="/media/product-thumbnails/cover.jpg"')
            self.assertContains(response, 'alt="Book with cover"')

    def test_product_admin_has_inline_image_upload(self):
        user = get_user_model().objects.create_superuser(
            email="admin@example.com",
            password="test-password",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("admin:main_product_add"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="productimage_set-0-image"')
        self.assertContains(response, 'enctype="multipart/form-data"')

    def test_product_image_admin_changelist_renders_thumbnail(self):
        user = get_user_model().objects.create_superuser(
            email="admin@example.com",
            password="test-password",
        )
        self.client.force_login(user)
        product = Product.objects.create(
            name="Book with cover",
            price="12.50",
            slug="book-with-cover",
        )

        with open("main/fixtures/the-cathedral-the-bazaar.jpg", "rb") as image_file:
            ProductImage.objects.create(
                product=product,
                image=ImageFile(image_file, name="cover.jpg"),
            )

        response = self.client.get(reverse("admin:main_productimage_changelist"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "<img")


from decimal import Decimal
from main import forms, models


class TestProductsPage(TestCase):
    def test_products_page_searches_name_and_description(self):
        matching = models.Product.objects.create(
            name="Cat Plush Toy",
            slug="cat-plush-toy",
            description="A soft little plush for your desk.",
            price=Decimal("10.00"),
        )
        models.Product.objects.create(
            name="Star Notebook",
            slug="star-notebook",
            description="Cute stationery for notes.",
            price=Decimal("5.00"),
        )

        response = self.client.get(reverse("products-all"), {"q": "plush"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["object_list"]), [matching])

    def test_empty_search_shows_zero_product_count(self):
        response = self.client.get(reverse("products-all"), {"q": "not-a-match"})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Showing 0 products")

    def test_search_pagination_preserves_query_and_inactive_tag_404(self):
        for i in range(6):
            models.Product.objects.create(
                name=f"Plush Friend {i}",
                slug=f"plush-friend-{i}",
                description="Soft plush",
                price=Decimal("9.00"),
            )
        models.ProductTag.objects.create(name="Hidden", slug="hidden", active=False)

        response = self.client.get(reverse("products-all"), {"q": "Plush"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "?q=Plush&page=2")

        inactive_tag_resp = self.client.get(reverse("products", kwargs={"tag": "hidden"}))
        self.assertEqual(inactive_tag_resp.status_code, 404)

    def test_products_page_returns_active(self):
        models.Product.objects.create(
            name="The cathedral and the bazaar",
            slug="cathedral-bazaar",
            price=Decimal("10.00"),
        )
        response = self.client.get(reverse("products", kwargs={"tag": "all"}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "PS STORE")
        product_list = models.Product.objects.active().order_by("name")
        self.assertEqual(
            list(response.context["object_list"]),
            list(product_list),
        )

    def test_products_page_filters_by_tags_and_active(self):
        cb = models.Product.objects.create(
            name="The cathedral and the bazaar",
            slug="cathedral-bazaar",
            price=Decimal("10.00"),
        )
        cb.tags.create(name="Open source", slug="opensource")
        models.Product.objects.create(
            name="Microsoft Windows guide",
            slug="microsoft-windows-guide",
            price=Decimal("12.00"),
        )
        response = self.client.get(reverse("products", kwargs={"tag": "opensource"}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "PS STORE")
        product_list = (
            models.Product.objects.active()
            .filter(tags__slug="opensource")
            .order_by("name")
        )
        self.assertEqual(
            list(response.context["object_list"]),
            list(product_list),
        )
        
class TestAccountPages(TestCase):
    def test_authenticated_user_sees_account_and_logout_without_login_signup(self):
        user = get_user_model().objects.create_user(
            email="signed-in@example.com",
            password="A-strong-password-123!",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("aboutUs"))
        self.assertContains(response, user.email)
        self.assertContains(response, reverse("address_list"))
        self.assertContains(response, reverse("wishlist"))
        self.assertContains(response, reverse("logout"))
        self.assertNotContains(response, reverse("signup"))
        self.assertNotContains(response, reverse("login"))

    def test_user_signup_page_loads_correctly(self):
        response = self.client.get(reverse("signup"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "signup.html")
        self.assertContains(response, "PS STORE")
        self.assertIsInstance(
        response.context["form"], forms.UserCreationForm
        )

    def test_user_signup_page_submission_works(self):
        post_data = {
            "email": "youe945@gmail.com",
            "password1": "stevie1280",
            "password2": "stevie1280",
            "next": "/products/",
        }
        with patch.object(forms.UserCreationForm, "send_mail") as mock_send:
            response = self.client.post(reverse("signup"), post_data)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/products/")
        self.assertTrue(
            get_user_model().objects.filter(email="youe945@gmail.com").exists()
        )
        self.assertIn("_auth_user_id", self.client.session)
        mock_send.assert_called_once()
        
    def test_address_list_page_returns_only_owned(self):
        user1 = models.User.objects.create_user(
        "user1", "pw432joij"
        )
        user2 = models.User.objects.create_user(
        "user2", "pw432joij"
        )
        models.Address.objects.create(
        user=user1,
        name="john kimball",
        address1="flat 2",
        address2="12 Stralz avenue",
        city="London",
        country="uk",
        )
        models.Address.objects.create(
        user=user2,
        name="marc kimball",
        address1="123 Deacon road",
        city="London",
        country="uk",
        )
        self.client.force_login(user2)
        response = self.client.get(reverse("address_list"))
        self.assertEqual(response.status_code, 200)
        address_list = models.Address.objects.filter(user=user2)
        self.assertEqual(
        list(response.context["object_list"]),
        list(address_list),
        )
    
    def test_address_create_stores_user(self):
        user1 = models.User.objects.create_user(
            "user1@example.com", "pw432joij"
        )
        post_data = {
            "name": "john kercher",
            "address1": "1 av st",
            "address2": "",
            "zip_code": "MA12GS",
            "city": "Manchester",
            "country": "uk",
        }
        self.client.force_login(user1)
        response = self.client.post(reverse("address_create"), post_data)
        self.assertRedirects(response, reverse("address_list"))
        self.assertTrue(models.Address.objects.filter(user=user1).exists())

    def test_address_create_form_handles_optional_next_parameter(self):
        user = models.User.objects.create_user(
            "address@example.com", "pw432joij"
        )
        self.client.force_login(user)
        url = reverse("address_create")
        next_url = reverse("address_select")

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["next_url"], "")

        response = self.client.get(url, {"next": next_url})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["next_url"], next_url)

        response = self.client.post(url, {"next": next_url})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["next_url"], next_url)
            
class TestBasketViews(TestCase):
    def test_cart_scripts_render_once(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(
            response.content.count(b'document.querySelectorAll(".product-quick-add")'),
            1,
        )

        response = self.client.get(reverse("products-all"))
        self.assertEqual(
            response.content.count(b'document.querySelectorAll(".product-quick-add")'),
            1,
        )

        product = Product.objects.create(
            name="Cart test product",
            slug="cart-test-product",
            price=Decimal("3.00"),
        )
        response = self.client.get(reverse("product", args=[product.slug]))
        self.assertEqual(
            response.content.count(b'const form = document.getElementById("addToCartForm");'),
            1,
        )

        response = self.client.get(reverse("basket"))
        self.assertEqual(response.content.count(b"function updateCartViaApi"), 1)

    def test_ajax_add_and_remove_cart_line(self):
        product = Product.objects.create(
            name="Cart test product",
            slug="cart-test-product",
            price=Decimal("3.00"),
        )

        add_response = self.client.post(
            reverse("add_to_basket"),
            {"product_id": product.id},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            HTTP_ACCEPT="application/json",
        )

        self.assertEqual(add_response.status_code, 200)
        self.assertEqual(add_response.json()["basket_count"], 1)
        line = models.BasketLine.objects.get(product=product)

        remove_response = self.client.post(
            reverse("cart_update"),
            json.dumps({"line_id": line.id, "action": "delete"}),
            content_type="application/json",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(remove_response.status_code, 200)
        self.assertEqual(remove_response.json()["status"], "success")
        self.assertTrue(remove_response.json()["is_empty"])
        self.assertFalse(models.BasketLine.objects.filter(pk=line.id).exists())

    def test_basket_api_handles_empty_or_invalid_inputs_without_500(self):
        empty_add = self.client.post(
            reverse("add_to_basket"),
            {},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            HTTP_ACCEPT="application/json",
        )
        self.assertEqual(empty_add.status_code, 400)

        bad_add = self.client.post(
            reverse("add_to_basket"),
            {"product_id": "abc"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            HTTP_ACCEPT="application/json",
        )
        self.assertEqual(bad_add.status_code, 400)

        product = Product.objects.create(
            name="Valid item", slug="valid-item", price=Decimal("5.00")
        )
        self.client.post(reverse("add_to_basket"), {"product_id": product.id})

        empty_update = self.client.post(reverse("cart_update"), {})
        self.assertEqual(empty_update.status_code, 404)

        bad_id_update = self.client.post(
            reverse("cart_update"),
            json.dumps({"line_id": "not-a-number", "action": "plus"}),
            content_type="application/json",
        )
        self.assertEqual(bad_id_update.status_code, 400)

        bad_qty_update = self.client.post(
            reverse("cart_update"),
            json.dumps({"product_id": product.id, "quantity": ["invalid"]}),
            content_type="application/json",
        )
        self.assertEqual(bad_qty_update.status_code, 400)

    def test_basket_merges_on_login_and_creates_order(self):
        user = models.User.objects.create_user("buyer@example.com", "pw432joij")
        p1 = Product.objects.create(name="P1", slug="p1", price=Decimal("4.00"))
        p2 = Product.objects.create(name="P2", slug="p2", price=Decimal("6.00"))

        existing_basket = models.Basket.objects.create(user=user)
        models.BasketLine.objects.create(basket=existing_basket, product=p1, quantity=1)

        # Guest adds p1 and p2
        self.client.post(reverse("add_to_basket"), {"product_id": p1.id, "quantity": 2})
        self.client.post(reverse("add_to_basket"), {"product_id": p2.id, "quantity": 1})

        self.client.force_login(user)
        self.client.get(reverse("basket"))
        existing_basket.refresh_from_db()
        self.assertEqual(existing_basket.count(), 4)

        address = models.Address.objects.create(
            user=user,
            name="Buyer",
            address1="123 Main St",
            zip_code="12000",
            city="Siem Reap",
            country="cam",
        )
        order = existing_basket.create_order(address, address)
        self.assertEqual(order.lines.count(), 4)
        existing_basket.refresh_from_db()
        self.assertEqual(existing_basket.status, models.Basket.SUBMITTED)

    def test_add_to_basket_loggedin_works(self):
        user1 = models.User.objects.create_user("user1@a.com", "pw432joij")
        cb = models.Product.objects.create(
            name="The cathedral and the bazaar",
            slug="cathedral-bazaar",
            price=Decimal("10.00"),
        )
        w = models.Product.objects.create(
            name="Microsoft Windows guide",
            slug="microsoft-windows-guide",
            price=Decimal("12.00"),
        )
        self.client.force_login(user1)
        response = self.client.post(
            reverse("add_to_basket"), {"product_id": cb.id}
        )
        self.assertEqual(response.status_code, 302)
        # Second addition of same product
        response = self.client.post(
            reverse("add_to_basket"), {"product_id": cb.id}
        )
        self.assertEqual(response.status_code, 302)
        # Verify basket exists
        self.assertTrue(
            models.Basket.objects.filter(user=user1).exists()
        )
        basket = models.Basket.objects.get(user=user1)
        # Verify the repeated addition increments the existing line.
        self.assertEqual(
            models.BasketLine.objects.filter(basket=basket).count(), 1
        )
        self.assertEqual(
            models.BasketLine.objects.get(basket=basket, product=cb).quantity,
            2,
        )

        # Add a different product.
        response = self.client.post(
            reverse("add_to_basket"), {"product_id": w.id}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            models.BasketLine.objects.filter(basket=basket).count(), 2
        )
        response = self.client.get(reverse("basket"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "3 items in basket")
        self.assertContains(response, "Basket")
        self.assertContains(response, "Quantity:")
        self.assertContains(response, "Delete:")
        self.assertContains(response, 'type="checkbox"')


class TestPage(TestCase):
    def test_add_to_basket_loggedin_works(self):
        user1 = models.User.objects.create_user(
            "user1@a.com", "pw432joij"
        )
        cb = models.Product.objects.create(
            name="The cathedral and the bazaar",
            slug="cathedral-bazaar",
            price=Decimal("10.00"),
        )
        w = models.Product.objects.create(
            name="Microsoft Windows guide",
            slug="microsoft-windows-guide",
            price=Decimal("12.00"),
        )
        self.client.force_login(user1)
        response = self.client.get(
            reverse("add_to_basket"), {"product_id": cb.id}
        )
        # Second addition of same product
        response = self.client.get(
            reverse("add_to_basket"), {"product_id": cb.id}
        )
        # Verify basket exists
        self.assertTrue(
            models.Basket.objects.filter(user=user1).exists()
        )
        # Verify single line item (quantity should increment)
        self.assertEqual(
            models.BasketLine.objects.filter(
                basket__user=user1
            ).count(),
            1,
        )
        # Add different product
        response = self.client.get(
            reverse("add_to_basket"), {"product_id": w.id}
        )
        # Verify two line items now
        self.assertEqual(
            models.BasketLine.objects.filter(
                basket__user=user1
            ).count(),
            2,
        )
