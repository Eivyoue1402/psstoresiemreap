from django.db import migrations


CATEGORIES = (
    ("Blind Box", "blind-box", "Surprise collectibles and mystery finds."),
    ("Wallet", "wallet", "Cute wallets and card holders."),
)


def add_store_categories(apps, schema_editor):
    ProductTag = apps.get_model("main", "ProductTag")
    database = schema_editor.connection.alias

    for name, slug, description in CATEGORIES:
        ProductTag.objects.using(database).get_or_create(
            slug=slug,
            defaults={
                "name": name,
                "description": description,
                "active": True,
            },
        )


class Migration(migrations.Migration):
    dependencies = [
        ("main", "0006_seed_store_categories"),
    ]

    operations = [
        migrations.RunPython(
            add_store_categories,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
