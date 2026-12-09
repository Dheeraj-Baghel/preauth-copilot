"""Where uploaded files live: a folder on disk (local work), or the database (hosts whose
disk is wiped on restart). Both offer the same two methods."""

from functools import lru_cache
from pathlib import Path
from typing import Protocol

from sqlalchemy.orm import Session, sessionmaker

from .config import get_settings
from .db import get_session_factory
from .models import StoredFile


class Storage(Protocol):
    def save(self, key: str, data: bytes) -> None: ...

    def read(self, key: str) -> bytes: ...


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("storage key escapes the storage root")
        return path

    def save(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()


class DatabaseStorage:
    """Files as rows. Simple and lasting; right for a demo's few megabytes, not for
    volume, where object storage is the place for them."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self.session_factory = session_factory

    def save(self, key: str, data: bytes) -> None:
        with self.session_factory() as session:
            session.merge(StoredFile(key=key, data=data))
            session.commit()

    def read(self, key: str) -> bytes:
        with self.session_factory() as session:
            stored = session.get(StoredFile, key)
        if stored is None:
            raise FileNotFoundError(key)
        return stored.data


@lru_cache
def get_storage() -> Storage:
    settings = get_settings()
    if settings.storage_backend == "database":
        return DatabaseStorage(get_session_factory())
    return LocalStorage(settings.storage_dir)
