"""Safe local staging for streamed multipart uploads."""

import os
import re
import uuid
from contextlib import contextmanager
from pathlib import Path

from werkzeug.utils import secure_filename


def display_filename(name):
    """Return a safe display-only basename; never use it as a storage path."""
    normalized = str(name or "").replace("\\", "/").split("/")[-1]
    safe = secure_filename(normalized)
    return (safe or "document")[:255]


def internal_path(directory, suffix=".upload"):
    """Create a generated storage path unrelated to untrusted filenames."""
    return Path(directory) / f"{uuid.uuid4().hex}{suffix}"


@contextmanager
def staged_upload(file_storage, directory, max_bytes, chunk_bytes=1024 * 1024):
    """Stream an upload to a generated temporary path and remove it afterwards."""
    if not file_storage or not file_storage.filename:
        raise ValueError("Choose a file before continuing.")
    path = internal_path(directory)
    total = 0
    try:
        with open(path, "xb") as destination:
            while chunk := file_storage.stream.read(chunk_bytes):
                total += len(chunk)
                if total > max_bytes:
                    limit_mb = max(1, (max_bytes + 1024 * 1024 - 1) // (1024 * 1024))
                    raise ValueError(f"The upload exceeds the {limit_mb} MB file limit.")
                destination.write(chunk)
        if total == 0:
            raise ValueError("Empty files are not supported.")
        yield path, total, display_filename(file_storage.filename)
    finally:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass


def signature_storage_name(file_name):
    """Build a readable but generated signature filename."""
    stem = Path(file_name).stem or "document"
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem)[:48].strip("_") or "document"
    return f"{stem}_{uuid.uuid4().hex[:12]}.sig"
