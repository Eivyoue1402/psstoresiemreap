from django.db import transaction

from . import models


def _merge_baskets(source_basket, target_basket):
    """Merge lines from an anonymous session basket into an existing user basket."""
    with transaction.atomic():
        for line in source_basket.basketline_set.all():
            existing, created = models.BasketLine.objects.get_or_create(
                basket=target_basket,
                product=line.product,
                defaults={"quantity": line.quantity},
            )
            if not created:
                existing.quantity += line.quantity
                existing.save(update_fields=["quantity"])
        source_basket.delete()


def basket_middleware(get_response):
    def middleware(request):
        basket_id = request.session.get("basket_id")
        request.basket = None

        if basket_id is not None:
            try:
                request.basket = models.Basket.objects.get(
                    id=basket_id, status=models.Basket.OPEN
                )
            except models.Basket.DoesNotExist:
                request.session.pop("basket_id", None)

        if request.user.is_authenticated and not request.user.is_anonymous:
            if (
                request.basket is not None
                and request.basket.user_id is not None
                and request.basket.user_id != request.user.id
            ):
                request.basket = None
                request.session.pop("basket_id", None)

            existing_user_basket = models.Basket.objects.filter(
                user=request.user, status=models.Basket.OPEN
            ).last()

            if request.basket is None:
                if existing_user_basket:
                    request.basket = existing_user_basket
                    request.session["basket_id"] = existing_user_basket.id
            elif request.basket.user_id is None:
                if existing_user_basket and existing_user_basket.id != request.basket.id:
                    _merge_baskets(request.basket, existing_user_basket)
                    request.basket = existing_user_basket
                    request.session["basket_id"] = existing_user_basket.id
                else:
                    request.basket.user = request.user
                    request.basket.save(update_fields=["user"])

        return get_response(request)

    return middleware
