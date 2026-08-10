"""Configurable file storage for recipe images."""

import os
from abc import ABC, abstractmethod

from flask import send_from_directory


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


_storage: StorageBackend | None = None


def init_storage(app) -> StorageBackend:
    """Initialise storage backend from application config."""
    global _storage
    backend = app.config.get("STORAGE_BACKEND", "local")
    if backend == "local":
        _storage = LocalStorageBackend(app.config["UPLOAD_FOLDER"])
    else:
        raise RuntimeError(f"Unsupported STORAGE_BACKEND: {backend}")
    return _storage


def get_storage() -> StorageBackend:
    if _storage is None:
        raise RuntimeError("Storage has not been initialised")
    return _storage
