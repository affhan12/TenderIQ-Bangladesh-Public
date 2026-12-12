"""Private file storage.

Development uses the local filesystem under ``STORAGE_DIR`` (outside any static path).
The ``Storage`` protocol keeps callers independent of the backend, so an
S3-compatible implementation can be added later without changing services.
Storage keys are internal and never returned by the API.
"""

from __future__ import annotations

import hashlib
import os
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Protocol

CHUNK = 1 << 20


@dataclass(slots=True, frozen=True)
class StoredFile:
    key: str
    size_bytes: int
    sha256: str
    head: bytes


class Storage(Protocol):
    def save_stream(self, stream: BinaryIO, folder: str, suffix: str, max_bytes: int) -> StoredFile: ...
    def path_for(self, key: str) -> Path: ...
    def delete(self, key: str) -> None: ...


class FileTooLargeError(ValueError):
    pass


class LocalPrivateStorage:
    def __init__(self, base_dir: Path) -> None:
        self.base = Path(base_dir).resolve()
        self.base.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        path = (self.base / key).resolve()
        if self.base not in path.parents:
            raise ValueError("Invalid storage key.")
        return path

    def save_stream(self, stream: BinaryIO, folder: str, suffix: str, max_bytes: int) -> StoredFile:
        """Stream to a temp file while hashing and enforcing the size limit, then move into place."""
        safe_folder = "/".join(p for p in folder.split("/") if p and p not in (".", ".."))
        key = f"{safe_folder}/{uuid.uuid4().hex}{suffix}"
        target = self._resolve(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(target.suffix + ".part")
        digest = hashlib.sha256()
        size = 0
        head = b""
        try:
            with tmp.open("wb") as out:
                while chunk := stream.read(CHUNK):
                    if not head:
                        head = chunk[:16]
                    size += len(chunk)
                    if size > max_bytes:
                        raise FileTooLargeError(f"File exceeds {max_bytes // (1024 * 1024)} MB.")
                    digest.update(chunk)
                    out.write(chunk)
            os.chmod(tmp, 0o600)
            tmp.replace(target)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        return StoredFile(key=key, size_bytes=size, sha256=digest.hexdigest(), head=head)

    def path_for(self, key: str) -> Path:
        return self._resolve(key)

    def delete(self, key: str) -> None:
        self._resolve(key).unlink(missing_ok=True)


_storage: LocalPrivateStorage | None = None


def get_storage() -> LocalPrivateStorage:
    global _storage  # noqa: PLW0603 - process-wide singleton
    if _storage is None:
        from app.core.config import get_settings

        _storage = LocalPrivateStorage(get_settings().storage_dir)
    return _storage
