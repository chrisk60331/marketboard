"""Storage abstraction layer for media files."""

import os
import shutil
import uuid
from abc import ABC, abstractmethod
from pathlib import Path


class StorageInterface(ABC):
    """Abstract base class for storage backends."""

    @abstractmethod
    def save(self, file_data: bytes, filename: str, app_id: str) -> str:
        """Save file and return the storage key."""
        pass

    @abstractmethod
    def get(self, storage_key: str) -> bytes:
        """Retrieve file data by storage key."""
        pass

    @abstractmethod
    def delete(self, storage_key: str) -> None:
        """Delete file by storage key."""
        pass

    @abstractmethod
    def get_url(self, storage_key: str) -> str:
        """Get URL to serve the file."""
        pass


class LocalStorage(StorageInterface):
    """Local filesystem storage implementation."""

    def __init__(self, base_path: str = None):
        if base_path is None:
            # Resolve path relative to project root (two levels up from src/)
            project_root = Path(__file__).parent.parent
            base_path = project_root / "static" / "uploads"
        self.base_path = Path(base_path).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _get_file_path(self, storage_key: str) -> Path:
        return self.base_path / storage_key

    def _generate_storage_key(self, filename: str, app_id: str) -> str:
        ext = Path(filename).suffix.lower()
        unique_name = f"{uuid.uuid4().hex}{ext}"
        return f"{app_id}/{unique_name}"

    def save(self, file_data: bytes, filename: str, app_id: str) -> str:
        storage_key = self._generate_storage_key(filename, app_id)
        file_path = self._get_file_path(storage_key)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_bytes(file_data)
        return storage_key

    def get(self, storage_key: str) -> bytes:
        file_path = self._get_file_path(storage_key)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {storage_key}")
        return file_path.read_bytes()

    def delete(self, storage_key: str) -> None:
        file_path = self._get_file_path(storage_key)
        if file_path.exists():
            file_path.unlink()
            if file_path.parent.exists() and not any(file_path.parent.iterdir()):
                file_path.parent.rmdir()

    def get_url(self, storage_key: str) -> str:
        return f"/uploads/{storage_key}"


def get_storage() -> StorageInterface:
    """Factory function to get storage backend."""
    return LocalStorage()
