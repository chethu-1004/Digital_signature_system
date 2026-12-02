"""Streaming SHA-256 helpers."""

import hashlib


def sha256_file(path, chunk_size=1024 * 1024):
    """Hash a file incrementally and return its lowercase hexadecimal digest."""
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        while chunk := source.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()
