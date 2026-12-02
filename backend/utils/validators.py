"""Validation for untrusted uploaded signature metadata."""

import base64
import binascii
import re
from datetime import datetime
from uuid import UUID


HASH_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def validate_signature_payload(payload):
    """Validate metadata and strict base64 encoding before cryptographic use."""
    if not isinstance(payload, dict):
        raise ValueError("Signature file must contain a JSON object.")
    required = ("version", "file_name", "file_size", "sha256", "algorithm", "hash_algorithm",
                "key_algorithm", "key_size", "signature_encoding", "signature", "created_at")
    missing = [field for field in required if field not in payload]
    if missing:
        raise ValueError("Signature file is missing required fields: " + ", ".join(missing))
    if payload["version"] != "1.0":
        raise ValueError("Unsupported signature file version.")
    if not isinstance(payload["file_name"], str) or not payload["file_name"].strip() or len(payload["file_name"]) > 255:
        raise ValueError("Signature file has an invalid file name.")
    if type(payload["file_size"]) is not int or payload["file_size"] < 0:
        raise ValueError("Signature file has an invalid file size.")
    if not isinstance(payload["sha256"], str) or not HASH_RE.fullmatch(payload["sha256"]):
        raise ValueError("Signature file has an invalid SHA-256 digest.")
    for field, expected in (("algorithm", "RSA-PSS"), ("hash_algorithm", "SHA-256"),
                            ("key_algorithm", "RSA"), ("signature_encoding", "base64")):
        if payload[field] != expected:
            raise ValueError(f"Unsupported {field.replace('_', ' ')}.")
    if type(payload["key_size"]) is not int or payload["key_size"] != 2048:
        raise ValueError("Signature file does not declare an RSA-2048 key.")
    if not isinstance(payload["created_at"], str) or len(payload["created_at"]) > 64:
        raise ValueError("Signature file has an invalid timestamp.")
    try:
        datetime.fromisoformat(payload["created_at"])
    except ValueError as exc:
        raise ValueError("Signature file has an invalid timestamp.") from exc
    try:
        signature = base64.b64decode(payload["signature"], validate=True)
    except (binascii.Error, ValueError, TypeError) as exc:
        raise ValueError("Signature data is not valid base64.") from exc
    if len(signature) != 256:
        raise ValueError("Signature data has an invalid RSA-2048 length.")
    if payload.get("signature_id") is not None:
        try:
            UUID(payload["signature_id"])
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Signature file has an invalid signature ID.") from exc
    if payload.get("key_fingerprint") is not None and (
        not isinstance(payload["key_fingerprint"], str) or not HASH_RE.fullmatch(payload["key_fingerprint"])
    ):
        raise ValueError("Signature file has an invalid key fingerprint.")
    payload = dict(payload)
    payload["sha256"] = payload["sha256"].lower()
    return payload, signature
