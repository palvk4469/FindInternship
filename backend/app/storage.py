"""Files on disk (resumes now; generated PDFs and screenshots later), scoped per user."""

import shutil
import uuid
from pathlib import Path

from app.config import get_settings


def user_dir(user_id: uuid.UUID) -> Path:
    return Path(get_settings().storage_dir).resolve() / "users" / str(user_id)


def save_bytes(user_id: uuid.UUID, folder: str, name: str, data: bytes) -> str:
    target = user_dir(user_id) / folder
    target.mkdir(parents=True, exist_ok=True)
    path = target / name
    path.write_bytes(data)
    return str(path.relative_to(user_dir(user_id)))


def resolve(user_id: uuid.UUID, relative: str) -> Path:
    base = user_dir(user_id)
    path = (base / relative).resolve()
    if not path.is_relative_to(base):
        raise ValueError("path escapes user storage")
    return path


def delete_user_files(user_id: uuid.UUID) -> None:
    shutil.rmtree(user_dir(user_id), ignore_errors=True)
