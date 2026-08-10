"""Configurable file storage for recipe images."""

import mimetypes
import os
from abc import ABC, abstractmethod

from flask import Response, send_from_directory


class StorageBackend(ABC):
    @abstractmethod
    def save_bytes(self, data: bytes, filename: str) -> str:
        pass

    @abstractmethod
    def save_file_storage(self, file_storage, filename: str) -> str:
        pass

    @abstractmethod
    def delete(self, filename: str) -> None:
        pass

    @abstractmethod
    def exists(self, filename: str) -> bool:
        pass

    @abstractmethod
    def send(self, filename: str):
        pass

    @abstractmethod
    def read_bytes(self, filename: str) -> bytes:
        pass


class LocalStorageBackend(StorageBackend):
    """Store files in a private local directory (development/default)."""

    def __init__(self, folder: str):
        self.folder = os.path.abspath(folder)
        os.makedirs(self.folder, exist_ok=True)

    def _safe_path(self, filename: str) -> str:
        safe_name = os.path.basename(filename)
        path = os.path.abspath(os.path.join(self.folder, safe_name))
        if not path.startswith(self.folder):
            raise ValueError("Invalid filename")
        return path

    def save_bytes(self, data: bytes, filename: str) -> str:
        safe_name = os.path.basename(filename)
        path = self._safe_path(safe_name)
        with open(path, "wb") as handle:
            handle.write(data)
        return safe_name

    def save_file_storage(self, file_storage, filename: str) -> str:
        safe_name = os.path.basename(filename)
        path = self._safe_path(safe_name)
        file_storage.save(path)
        return safe_name

    def delete(self, filename: str) -> None:
        if not filename:
            return
        path = self._safe_path(filename)
        if os.path.isfile(path):
            os.remove(path)

    def exists(self, filename: str) -> bool:
        if not filename:
            return False
        return os.path.isfile(self._safe_path(filename))

    def send(self, filename: str):
        safe_name = os.path.basename(filename)
        return send_from_directory(self.folder, safe_name)

    def read_bytes(self, filename: str) -> bytes:
        path = self._safe_path(filename)
        with open(path, "rb") as handle:
            return handle.read()


class SupabaseStorageBackend(StorageBackend):
    """Store files in a private Supabase Storage bucket (production)."""

    def __init__(self, url: str, service_role_key: str, bucket: str):
        from supabase import create_client

        self.bucket = bucket
        self.client = create_client(url, service_role_key)

    def _safe_name(self, filename: str) -> str:
        safe_name = os.path.basename(filename)
        if not safe_name or safe_name in {".", ".."}:
            raise ValueError("Invalid filename")
        return safe_name

    def _content_type(self, filename: str) -> str:
        guessed, _ = mimetypes.guess_type(filename)
        return guessed or "application/octet-stream"

    def save_bytes(self, data: bytes, filename: str) -> str:
        safe_name = self._safe_name(filename)
        self.client.storage.from_(self.bucket).upload(
            path=safe_name,
            file=data,
            file_options={"content-type": self._content_type(safe_name), "upsert": "true"},
        )
        return safe_name

    def save_file_storage(self, file_storage, filename: str) -> str:
        safe_name = self._safe_name(filename)
        data = file_storage.read()
        return self.save_bytes(data, safe_name)

    def delete(self, filename: str) -> None:
        if not filename:
            return
        safe_name = self._safe_name(filename)
        self.client.storage.from_(self.bucket).remove([safe_name])

    def exists(self, filename: str) -> bool:
        if not filename:
            return False
        try:
            self.read_bytes(filename)
            return True
        except Exception:
            return False

    def send(self, filename: str):
        safe_name = self._safe_name(filename)
        data = self.client.storage.from_(self.bucket).download(safe_name)
        return Response(data, mimetype=self._content_type(safe_name))

    def read_bytes(self, filename: str) -> bytes:
        safe_name = self._safe_name(filename)
        return self.client.storage.from_(self.bucket).download(safe_name)


_storage: StorageBackend | None = None


def init_storage(app) -> StorageBackend:
    """Initialise storage backend from application config."""
    global _storage
    backend = app.config.get("STORAGE_BACKEND", "local")
    if backend == "local":
        _storage = LocalStorageBackend(app.config["UPLOAD_FOLDER"])
    elif backend == "supabase":
        url = os.environ.get("SUPABASE_URL", "").strip()
        key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        bucket = os.environ.get("SUPABASE_STORAGE_BUCKET", "recipe-images").strip()
        if not url or not key:
            raise RuntimeError(
                "Supabase storage requires SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY"
            )
        _storage = SupabaseStorageBackend(url, key, bucket)
    else:
        raise RuntimeError(f"Unsupported STORAGE_BACKEND: {backend}")
    return _storage


def get_storage() -> StorageBackend:
    if _storage is None:
        raise RuntimeError("Storage has not been initialised")
    return _storage
