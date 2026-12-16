import mimetypes
import os
import urllib.error
import urllib.parse
import urllib.request
import uuid

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage, Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class VercelBlobStorage(Storage):
    """Django storage backend using Vercel Blob for media uploads."""

    api_base = "https://blob.vercel-storage.com"

    def __init__(self, token=None):
        self.token = token or os.environ.get("BLOB_READ_WRITE_TOKEN", "")
        self._local = FileSystemStorage(
            location=settings.MEDIA_ROOT, base_url=settings.MEDIA_URL
        )

    @property
    def store_id(self):
        parts = self.token.split("_")
        if len(parts) >= 4 and parts[0] == "vercel" and parts[1] == "blob":
            return parts[3].lower()
        return ""

    def _blob_url(self, name):
        clean_name = name.lstrip("/")
        encoded_path = urllib.parse.quote(clean_name, safe="/")
        return f"https://{self.store_id}.public.blob.vercel-storage.com/{encoded_path}"

    def get_available_name(self, name, max_length=None):
        dir_name, file_name = os.path.split(name)
        stem, ext = os.path.splitext(file_name)
        unique_name = f"{stem}_{uuid.uuid4().hex[:8]}{ext}"
        candidate = os.path.join(dir_name, unique_name) if dir_name else unique_name
        if max_length and len(candidate) > max_length:
            overflow = len(candidate) - max_length
            trimmed_stem = stem[: max(1, len(stem) - overflow)]
            candidate = (
                os.path.join(dir_name, f"{trimmed_stem}_{uuid.uuid4().hex[:8]}{ext}")
                if dir_name
                else f"{trimmed_stem}_{uuid.uuid4().hex[:8]}{ext}"
            )
        return candidate.replace("\\", "/")

    def _open(self, name, mode="rb"):
        if self._local.exists(name):
            return self._local.open(name, mode=mode)
        with urllib.request.urlopen(self.url(name), timeout=20) as response:
            return ContentFile(response.read(), name=name)

    def _save(self, name, content):
        clean_name = name.lstrip("/").replace("\\", "/")
        if hasattr(content, "seek"):
            content.seek(0)
        data = content.read()
        content_type, _ = mimetypes.guess_type(clean_name)
        encoded_path = urllib.parse.quote(clean_name, safe="/")
        request = urllib.request.Request(
            f"{self.api_base}/{encoded_path}",
            data=data,
            method="PUT",
            headers={
                "Authorization": f"Bearer {self.token}",
                "x-api-version": "7",
                "x-access": "public",
                "x-add-random-suffix": "0",
                "content-type": content_type or "application/octet-stream",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            response.read()
        return clean_name

    def delete(self, name):
        if not name:
            return
        if self._local.exists(name):
            return
        import json

        request = urllib.request.Request(
            f"{self.api_base}/delete",
            data=json.dumps({"urls": [self.url(name)]}).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {self.token}",
                "x-api-version": "7",
                "content-type": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=20):
                pass
        except urllib.error.HTTPError:
            pass

    def exists(self, name):
        if self._local.exists(name):
            return True
        if not self.store_id:
            return False
        request = urllib.request.Request(self.url(name), method="HEAD")
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status == 200
        except urllib.error.HTTPError:
            return False

    def url(self, name):
        if name.startswith(("http://", "https://")):
            return name
        if self._local.exists(name):
            return self._local.url(name)
        return self._blob_url(name)
