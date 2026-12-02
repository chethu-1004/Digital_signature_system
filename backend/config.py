"""Application paths and size limits."""

import os
from pathlib import Path


class Config:
    """Default configuration, resolved relative to the project directory."""

    BASE_DIR = Path(__file__).resolve().parent.parent
    DATA_DIR = BASE_DIR / "data"
    DATABASE = DATA_DIR / "signsecure.db"
    KEYS_DIR = BASE_DIR / "keys"
    PRIVATE_KEY_PATH = KEYS_DIR / "private_key.pem"
    PUBLIC_KEY_PATH = KEYS_DIR / "public_key.pem"
    PDF_SIGNING_P12_PATH = os.environ.get("SIGNSECURE_PDF_P12_PATH")
    PDF_SIGNING_P12_PASSWORD = os.environ.get("SIGNSECURE_PDF_P12_PASSWORD")
    PDF_SIGNING_CA_CHAIN_PATH = os.environ.get("SIGNSECURE_PDF_CA_CHAIN_PATH")
    SIGNATURES_DIR = BASE_DIR / "signatures"
    SIGNED_DOCUMENTS_DIR = BASE_DIR / "signed_documents"
    REPORTS_DIR = BASE_DIR / "reports"
    UPLOADS_DIR = BASE_DIR / "uploads"
    MAX_UPLOAD_BYTES = 50 * 1024 * 1024
    UPLOAD_CHUNK_BYTES = 1024 * 1024
