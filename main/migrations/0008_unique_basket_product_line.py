from django.db import migrations, models
from django.db.models import Count


def merge_duplicate_basket_lines(apps, schema_editor):
    BasketLine = apps.get_model("main", "BasketLine")
    database = schema_editor.connection.alias
    duplicate_groups = (
        BasketLine.objects.using(database)
        .values("basket_id", "product_id")
        .annotate(line_count=Count("pk"))
        .filter(line_count__gt=1)
    )

    for group in duplicate_groups.iterator():
        lines = list(
            BasketLine.objects.using(database)
            .filter(
                basket_id=group["basket_id"],
                product_id=group["product_id"],
            )
            .order_by("pk")
        )
        keeper, *duplicates = lines
        keeper.quantity = sum(line.quantity for line in lines)
        keeper.save(using=database, update_fields=["quantity"])
        for duplicate in duplicates:
            duplicate.delete(using=database)


class Migration(migrations.Migration):
    dependencies = [
        ("main", "0007_add_blind_box_and_wallet_categories"),
    ]

    operations = [
        migrations.RunPython(
            merge_duplicate_basket_lines,
            reverse_code=migrations.RunPython.noop,
        ),
        migrations.AddConstraint(
            model_name="basketline",
            constraint=models.UniqueConstraint(
                fields=("basket", "product"),
                name="uniq_basket_product_line",
            ),
        ),
    ]
