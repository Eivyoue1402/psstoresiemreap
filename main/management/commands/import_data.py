import csv
import os
from collections import Counter

from django.core.files.images import ImageFile
from django.core.management.base import BaseCommand
from django.template.defaultfilters import slugify

from main import models


class Command(BaseCommand):
    help = "Import products for PS STORE"

    def add_arguments(self, parser):
        parser.add_argument("csvfile", type=str)
        parser.add_argument("image_basedir", type=str)

    def handle(self, *args, **options):
        self.stdout.write("Importing products")
        counts = Counter(
            products=0,
            products_created=0,
            tags=0,
            tags_created=0,
            images=0,
        )

        with open(options["csvfile"], newline="", encoding="utf-8-sig") as csv_file:
            reader = csv.DictReader(csv_file)
            for row in reader:
                product_name = row["name"]
                product, created = models.Product.objects.get_or_create(
                    name=product_name,
                    defaults={
                        "price": row["price"],
                        "slug": slugify(product_name),
                    },
                )
                product.price = row["price"]
                product.description = row["description"]
                product.slug = slugify(product_name)
                product.save()

                for imported_tag in row.get("tags", "").split("|"):
                    tag_name = imported_tag.strip()
                    if not tag_name:
                        continue
                    tag, tag_created = models.ProductTag.objects.get_or_create(
                        name=tag_name,
                        defaults={"slug": slugify(tag_name)},
                    )
                    product.tags.add(tag)
                    counts["tags"] += 1
                    counts["tags_created"] += tag_created

                image_filename = row.get("image_filename", "").strip()
                if image_filename:
                    image_path = os.path.join(
                        options["image_basedir"], image_filename
                    )
                    with open(image_path, "rb") as image_file:
                        image = models.ProductImage(
                            product=product,
                            image=ImageFile(image_file, name=image_filename),
                        )
                        image.save()
                    counts["images"] += 1

                counts["products"] += 1
                counts["products_created"] += created

        self.stdout.write(
            "Products processed=%d (created=%d)"
            % (counts["products"], counts["products_created"])
        )
        self.stdout.write(
            "Tags processed=%d (created=%d)"
            % (counts["tags"], counts["tags_created"])
        )
        self.stdout.write("Images processed=%d" % counts["images"])