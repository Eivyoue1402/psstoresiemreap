import json
import logging
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Case, IntegerField, Q, Value, When
from django.http import HttpResponseBadRequest, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import exceptions, reverse, reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.views.generic import FormView, View, TemplateView
from django.views.generic.detail import DetailView
from django.views.generic.list import ListView
from django.views.generic.edit import CreateView, UpdateView, DeleteView

from . import forms, models
from .forms import ContactForm, UserCreationForm

logger = logging.getLogger(__name__)

STORE_CATEGORY_SLUGS = (
    "plushies",
    "accessories",
    "keychains",
    "stationery",
    "gifts",
    "blind-box",
    "wallet",
    "other-cute-items",
)


def get_store_categories():
    category_order = Case(
        *(
            When(slug=slug, then=Value(position))
            for position, slug in enumerate(STORE_CATEGORY_SLUGS)
        ),
        default=Value(len(STORE_CATEGORY_SLUGS)),
        output_field=IntegerField(),
    )
    return models.ProductTag.objects.filter(active=True).order_by(
        category_order, "id"
    )


def get_wishlist_product_ids(user, products):
    if not user.is_authenticated:
        return set()

    product_ids = [product.pk for product in products]
    return set(
        models.WishlistItem.objects.filter(
            user=user, product_id__in=product_ids
        ).values_list("product_id", flat=True)
    )


def contact(request):
    success = False
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            form.send_mail()
            success = True
            form = ContactForm()
    else:
        form = ContactForm()
    return render(request, "Contact.html", {"form": form, "success": success})


class ProductListView(ListView):
    template_name = "main/product_list.html"
    paginate_by = 4

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["tags"] = get_store_categories()
        context["search_query"] = self.request.GET.get("q", "").strip()
        context["wishlist_product_ids"] = get_wishlist_product_ids(
            self.request.user, context["page_obj"].object_list
        )
        return context

    def get_queryset(self):
        tag = self.kwargs.get("tag", "all")
        self.tag = None
        if tag != "all":
            self.tag = get_object_or_404(
                models.ProductTag.objects.filter(active=True), slug=tag
            )
        if self.tag:
            products = models.Product.objects.active().filter(tags=self.tag)
        else:
            products = models.Product.objects.active()
        query = self.request.GET.get("q", "").strip()
        if query:
            products = products.filter(
                Q(name__icontains=query)
                | Q(description__icontains=query)
                | Q(tags__name__icontains=query)
            ).distinct()
        return products.prefetch_related("productimage_set", "tags").order_by("name")


class ProductDetailView(DetailView):
    model = models.Product
    template_name = "main/product_detail.html"
    context_object_name = "product"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return models.Product.objects.active().prefetch_related("productimage_set")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["wishlist_product_ids"] = get_wishlist_product_ids(
            self.request.user, [context["product"]]
        )
        return context


class SignupView(FormView):
    template_name = "signup.html"
    form_class = UserCreationForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["next_url"] = (
            self.request.POST.get("next")
            or self.request.GET.get("next")
            or "/"
        )
        return context

    def get_success_url(self):
        next_url = self.request.POST.get("next", "/")
        if url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            return next_url
        return "/"

    def form_valid(self, form):
        user = form.save()
        authenticated_user = authenticate(
            self.request,
            email=form.cleaned_data["email"],
            password=form.cleaned_data["password1"],
        )
        if authenticated_user is None:
            raise RuntimeError("Newly created user could not be authenticated.")
        login(self.request, authenticated_user)
        form.send_mail()
        messages.info(self.request, "You signed up successfully.")
        logger.info("New signup for email=%s through SignupView", user.email)
        return HttpResponseRedirect(self.get_success_url())

    def form_invalid(self, form):
        next_url = self.request.POST.get("next", "")
        if "#" in next_url and url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            for field_name, errors in form.errors.items():
                label = form.fields[field_name].label if field_name in form.fields else ""
                for error in errors:
                    messages.error(self.request, f"{label}: {error}" if label else error)
            return HttpResponseRedirect(next_url)
        return self.render_to_response(self.get_context_data(form=form))
class AddressListView(LoginRequiredMixin, ListView):
    model = models.Address
    template_name = "address_list.html"

    def get_queryset(self):
        return self.model.objects.filter(user=self.request.user)


class AddressCreateView(LoginRequiredMixin, CreateView):
    model = models.Address
    template_name = "address_form.html"
    form_class = forms.AddressForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["next_url"] = (
            self.request.GET.get("next")
            or self.request.POST.get("next", "")
        )
        return context

    def get_success_url(self):
        next_url = self.request.GET.get("next") or self.request.POST.get("next")
        if next_url and url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            return next_url
        return reverse_lazy("address_list")

    def form_valid(self, form):
        obj = form.save(commit=False)
        obj.user = self.request.user
        obj.save()
        messages.success(self.request, "Address saved successfully.")
        return super().form_valid(form)


class AddressUpdateView(LoginRequiredMixin, UpdateView):
    model = models.Address
    template_name = "address_form.html"
    form_class = forms.AddressForm
    success_url = reverse_lazy("address_list")

    def get_queryset(self):
        return self.model.objects.filter(user=self.request.user)


class AddressDeleteView(LoginRequiredMixin, DeleteView):
    model = models.Address
    template_name = "address_confirm_delete.html"
    success_url = reverse_lazy("address_list")

    def get_queryset(self):
        return self.model.objects.filter(user=self.request.user)


def _parse_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def add_to_basket(request):
    is_ajax = (
        request.headers.get("x-requested-with") == "XMLHttpRequest"
        or "application/json" in request.headers.get("accept", "")
        or request.content_type == "application/json"
    )

    product_id = None
    quantity = 1
    if request.content_type == "application/json":
        try:
            body_data = json.loads(request.body or "{}")
            if isinstance(body_data, dict):
                product_id = body_data.get("product_id")
                parsed_qty = _parse_int(body_data.get("quantity", 1))
                quantity = parsed_qty if parsed_qty is not None else 1
        except (ValueError, TypeError):
            pass
    else:
        product_id = request.POST.get("product_id") or request.GET.get("product_id")
        parsed_qty = _parse_int(
            request.POST.get("quantity") or request.GET.get("quantity") or 1
        )
        quantity = parsed_qty if parsed_qty is not None else 1

    if quantity < 1:
        quantity = 1

    product_pk = _parse_int(product_id)
    if product_pk is None or product_pk < 1:
        if is_ajax:
            return JsonResponse(
                {"status": "error", "message": "Invalid product_id"}, status=400
            )
        return HttpResponseBadRequest("Invalid product_id")

    product = get_object_or_404(
        models.Product.objects.active().filter(in_stock=True),
        pk=product_pk,
    )
    basket = request.basket

    if not basket:
        user = request.user if request.user.is_authenticated else None
        basket = models.Basket.objects.create(user=user)
        request.session["basket_id"] = basket.id
        request.basket = basket

    basketline, created = models.BasketLine.objects.get_or_create(
        basket=basket, product=product
    )
    if created:
        basketline.quantity = quantity
    else:
        basketline.quantity += quantity
    basketline.save()

    if is_ajax:
        return JsonResponse({
            "status": "success",
            "message": f"Added {product.name} to cart.",
            "product_name": product.name,
            "product_id": product.id,
            "quantity": basketline.quantity,
            "basket_count": basket.count(),
            "total_price": f"{basket.total_price:.2f}",
        })

    messages.success(request, f"Added {product.name} to your cart.")
    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER")
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return HttpResponseRedirect(next_url)

    return HttpResponseRedirect(reverse("basket"))


@require_POST
def toggle_wishlist(request, slug):
    next_url = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = reverse("home")

    if not request.user.is_authenticated:
        login_url = f"{reverse('login')}?{urlencode({'next': next_url})}"
        return redirect(login_url)

    product = get_object_or_404(models.Product.objects.active(), slug=slug)
    item, created = models.WishlistItem.objects.get_or_create(
        user=request.user, product=product
    )
    if created:
        messages.success(request, f"{product.name} was added to your wishlist.")
    else:
        item.delete()
        messages.info(request, f"{product.name} was removed from your wishlist.")

    return redirect(next_url)


@login_required
def wishlist(request):
    wishlist_products = (
        models.Product.objects.active()
        .filter(wishlist_entries__user=request.user)
        .prefetch_related("productimage_set", "tags")
        .order_by("-wishlist_entries__date_added")
    )
    return render(
        request,
        "main/wishlist.html",
        {
            "wishlist_products": wishlist_products,
            "wishlist_product_ids": get_wishlist_product_ids(
                request.user, wishlist_products
            ),
        },
    )


@require_POST
def update_basket_line(request):
    basket = request.basket
    if not basket:
        return JsonResponse({"status": "error", "message": "No active cart found"}, status=400)

    if request.content_type == "application/json":
        try:
            data = json.loads(request.body or "{}")
            if not isinstance(data, dict):
                data = {}
        except (ValueError, TypeError):
            data = {}
    else:
        data = request.POST

    line_id = data.get("line_id")
    product_id = data.get("product_id")
    action = data.get("action")  # 'plus', 'minus', 'delete'
    quantity = data.get("quantity")

    basketline = None
    if line_id is not None and line_id != "":
        line_pk = _parse_int(line_id)
        if line_pk is None:
            return JsonResponse({"status": "error", "message": "Invalid line_id"}, status=400)
        basketline = models.BasketLine.objects.filter(basket=basket, pk=line_pk).first()
    elif product_id is not None and product_id != "":
        product_pk = _parse_int(product_id)
        if product_pk is None:
            return JsonResponse({"status": "error", "message": "Invalid product_id"}, status=400)
        basketline = models.BasketLine.objects.filter(basket=basket, product_id=product_pk).first()

    if not basketline:
        return JsonResponse({"status": "error", "message": "Item not found in cart"}, status=404)

    deleted = False
    if action == "delete":
        basketline.delete()
        deleted = True
    elif action == "plus":
        basketline.quantity += 1
        basketline.save()
    elif action == "minus":
        if basketline.quantity > 1:
            basketline.quantity -= 1
            basketline.save()
        else:
            basketline.delete()
            deleted = True
    elif quantity is not None:
        q = _parse_int(quantity)
        if q is None:
            return JsonResponse({"status": "error", "message": "Invalid quantity"}, status=400)
        if q <= 0:
            basketline.delete()
            deleted = True
        else:
            basketline.quantity = q
            basketline.save()
    else:
        return JsonResponse({"status": "error", "message": "No valid action or quantity"}, status=400)

    return JsonResponse({
        "status": "success",
        "basket_count": basket.count(),
        "total_price": f"{basket.total_price:.2f}",
        "line_id": line_id or (basketline.id if not deleted else None),
        "line_quantity": basketline.quantity if not deleted else 0,
        "line_total": f"{basketline.line_total:.2f}" if not deleted else "0.00",
        "is_deleted": deleted,
        "is_empty": basket.is_empty(),
    })


def manage_basket(request):
    basket = request.basket
    if not basket:
        return render(request, "main/basket.html", {"formset": None})

    if request.method == "POST":
        formset = forms.BasketLineFormSet(request.POST, instance=basket)
        if formset.is_valid():
            formset.save()
            messages.success(request, "Cart updated successfully.")
            return redirect("basket")
    else:
        formset = forms.BasketLineFormSet(instance=basket)

    if basket.is_empty():
        formset = None
    return render(request, "main/basket.html", {"formset": formset})


class AddressSelectionView(LoginRequiredMixin, FormView):
    template_name = "address_select.html"
    form_class = forms.AddressSelectionForm
    success_url = reverse_lazy("checkout_done")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def form_valid(self, form):
        basket = self.request.basket
        if not basket or basket.is_empty() or basket.status != models.Basket.OPEN:
            form.add_error(None, "Your basket is empty or has already been submitted.")
            return self.form_invalid(form)

        order = basket.create_order(
            form.cleaned_data["billing_address"],
            form.cleaned_data["shipping_address"],
        )
        self.request.session.pop("basket_id", None)
        self.request.session["last_order_id"] = order.id
        messages.success(self.request, f"Order #{order.id} placed successfully!")
        return super().form_valid(form)


class OrderDoneView(LoginRequiredMixin, TemplateView):
    template_name = "order_done.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        order_id = self.request.session.pop("last_order_id", None)
        if order_id:
            try:
                context["order"] = models.Order.objects.get(
                    id=order_id, user=self.request.user
                )
            except models.Order.DoesNotExist:
                pass
        return context


class HomeView(TemplateView):
    template_name = "home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["featured_products"] = list(
            models.Product.objects.active()
            .prefetch_related("productimage_set", "tags")
            .order_by("-date_updated")[:12]
        )
        context["tags"] = get_store_categories()
        context["wishlist_product_ids"] = get_wishlist_product_ids(
            self.request.user, context["featured_products"]
        )
        return context

            