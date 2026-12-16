from django.db import migrations


CATEGORIES = (
    ("Plushies", "plushies", "Soft toys and plush friends."),
    ("Accessories", "accessories", "Cute accessories for everyday."),
    ("Keychains", "keychains", "Little charms to take along."),
    ("Stationery", "stationery", "Colorful supplies for notes and plans."),
    ("Gifts", "gifts", "Small gifts for someone special."),
    ("Other Cute Items", "other-cute-items", "More adorable finds to explore."),
)


def create_store_categories(apps, schema_editor):
    ProductTag = apps.get_model("main", "ProductTag")
    database = schema_editor.connection.alias

    for name, slug, description in CATEGORIES:
        tags = ProductTag.objects.using(database).filter(slug=slug)
        if not tags.exists():
            ProductTag.objects.using(database).create(
                name=name,
                slug=slug,
                description=description,
                active=True,
            )


class Migration(migrations.Migration):
    dependencies = [
        ("main", "0005_order_orderline"),
    ]

    operations = [
        migrations.RunPython(
            create_store_categories,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
