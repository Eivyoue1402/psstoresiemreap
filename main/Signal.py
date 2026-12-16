from io import BytesIO
import logging
import os
from PIL import Image
from django.core.files.base import ContentFile
from django.db.models.signals import pre_save
from django.dispatch import receiver
from .models import ProductImage

THUMBNAIL_SIZE = (300, 300)
logger = logging.getLogger(__name__)


@receiver(pre_save, sender=ProductImage)
def generate_thumbnail(sender, instance, **kwargs):
    logger.info("Generating thumbnail for product %d", instance.product.id)
    if hasattr(instance.image, "seek"):
        instance.image.seek(0)
    image = Image.open(instance.image)
    image = image.convert("RGB")
    image.thumbnail(THUMBNAIL_SIZE, Image.LANCZOS)

    temp_thumb = BytesIO()
    image.save(temp_thumb, "JPEG")
    temp_thumb.seek(0)
    if hasattr(instance.image, "seek"):
        instance.image.seek(0)

    base_name = os.path.splitext(os.path.basename(instance.image.name))[0]
    thumb_name = f"{base_name}.jpg"
    # set save=False, otherwise it will run in an infinite loop
    instance.thumbnail.save(
        thumb_name,
        ContentFile(temp_thumb.read()),
        save=False,
    )
    temp_thumb.close()