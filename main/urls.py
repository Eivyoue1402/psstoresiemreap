from django.contrib.auth import views as auth_views
from django.urls import path
from django.views.generic import TemplateView

from .forms import UserLoginForm
from . import views
from .views import ProductDetailView, ProductListView, SignupView, contact

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("aboutUs/", TemplateView.as_view(template_name="aboutUs.html"), name="aboutUs"),
    path("contact/", contact, name="contact"),
    path("products/", ProductListView.as_view(), name="products-all"),
    path("product/<slug:slug>/", ProductDetailView.as_view(), name="product"),
    path("products/<slug:tag>/", ProductListView.as_view(), name="products"),
    path("signup/", SignupView.as_view(), name="signup"),
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="login.html",
            authentication_form=UserLoginForm,
            redirect_authenticated_user=True,
            next_page="/",
        ),
        name="login",
    ),
    path(
        "logout/",
        auth_views.LogoutView.as_view(next_page="/"),
        name="logout",
    ),
    path("address/", views.AddressListView.as_view(), name="address_list"),
    path(
        "address/create/",
        views.AddressCreateView.as_view(),
        name="address_create",
    ),
    path(
        "address/<int:pk>/",
        views.AddressUpdateView.as_view(),
        name="address_update",
    ),
    path(
        "address/<int:pk>/delete/",
        views.AddressDeleteView.as_view(),
        name="address_delete",
    ),
    path("add_to_basket/", views.add_to_basket, name="add_to_basket"),
    path("wishlist/", views.wishlist, name="wishlist"),
    path(
        "wishlist/toggle/<slug:slug>/",
        views.toggle_wishlist,
        name="wishlist_toggle",
    ),
    path("api/cart/update/", views.update_basket_line, name="cart_update"),
    path('basket/', views.manage_basket, name="basket"),
    path("order/done/", views.OrderDoneView.as_view(), name="checkout_done"),
    path("order/address_select/", views.AddressSelectionView.as_view(), name="address_select"),
    ]
