"""Signature verification and verification-history endpoints."""

import json
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request

from ..crypto.hashing import sha256_file
from ..crypto.key_manager import key_fingerprint, load_public_key
from ..crypto.verifier import verify_digest
from ..database import transaction
from ..utils.file_utils import staged_upload
from ..utils.geolocation import encode_location
from ..utils.validators import validate_signature_payload
from .common import failure, stage_settings, utc_now

verification_bp = Blueprint("verification", __name__)


def _signature_association(signature_id, signed_hash, fingerprint, signature_bytes):
    """Associate an upload only when its cryptographic fields match our stored record."""
    if not signature_id:
        return None
    from ..database import get_db
    row = get_db().execute("SELECT * FROM signatures WHERE id=?", (signature_id,)).fetchone()
    if not row or row["sha256"] != signed_hash or row["key_fingerprint"] != fingerprint:
        return None
    try:
        stored = json.loads((Path(current_app.config["SIGNATURES_DIR"]) / row["signature_file"]).read_text(encoding="utf-8"))
        _payload, stored_signature = validate_signature_payload(stored)
    except (OSError, ValueError, json.JSONDecodeError):
        return None
    return row["id"] if stored_signature == signature_bytes else None


@verification_bp.post("/verify")
def verify_document():
    file_storage = request.files.get("file")
    signature_storage = request.files.get("signature")
    verification_location_json = encode_location(request.form.get("location"))
    verification_location = json.loads(verification_location_json) if verification_location_json else None
    if signature_storage and signature_storage.filename and not signature_storage.filename.lower().endswith(".sig"):
        return failure("Choose a .sig signature file.")
    directory, limit, chunk = stage_settings()
    try:
        with staged_upload(file_storage, directory, limit, chunk) as (document_path, file_size, file_name):
            current_hash = sha256_file(document_path, chunk)
            with staged_upload(signature_storage, directory, min(limit, 2 * 1024 * 1024), chunk) as (signature_path, _sig_size, _sig_name):
                try:
                    raw = Path(signature_path).read_text(encoding="utf-8")
                    payload, signature_bytes = validate_signature_payload(json.loads(raw))
                except (UnicodeDecodeError, json.JSONDecodeError) as error:
                    raise ValueError("Signature file is not valid UTF-8 JSON.") from error
                signing_location_json = encode_location(payload.get("signing_location"))
                signing_location = json.loads(signing_location_json) if signing_location_json else None
                signed_hash = payload["sha256"]
                hash_match = current_hash == signed_hash
                public_key = load_public_key(current_app.config["PUBLIC_KEY_PATH"])
                fingerprint = key_fingerprint(public_key)
                declared_fingerprint = payload.get("key_fingerprint")
                key_match = declared_fingerprint is None or declared_fingerprint.lower() == fingerprint
                signature_valid = key_match and verify_digest(public_key, bytes.fromhex(signed_hash), signature_bytes)
                valid = bool(hash_match and signature_valid)
                if valid:
                    explanation = "The uploaded document matches the signed SHA-256 digest, and RSA-PSS verification succeeded with the current public key."
                elif not key_match:
                    explanation = "The signature identifies a different public key than the currently installed key pair."
                elif not hash_match and signature_valid:
                    explanation = "The signature authenticates a different SHA-256 digest than the uploaded document. The document may have changed or may be a different file."
                elif not hash_match:
                    explanation = "The current document digest differs from the signed digest, and the signature could not be validated against the installed key."
                else:
                    explanation = "The document digest matches the metadata, but RSA-PSS signature verification failed."
                verified_at = utc_now()
                association_id = _signature_association(payload.get("signature_id"), signed_hash,
                                                        declared_fingerprint or fingerprint, signature_bytes)
                with transaction() as connection:
                    cursor = connection.execute(
                        """INSERT INTO verification_history
                           (signature_id, file_name, signed_file_name, file_size, current_hash, signed_hash,
                             result, verified_at, key_size, signature_created_at, explanation,
                            signing_location_json, verification_location_json)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (association_id, file_name, payload["file_name"], file_size, current_hash, signed_hash,
                         "valid" if valid else "invalid", verified_at, 2048, payload["created_at"], explanation,
                         signing_location_json, verification_location_json),
                    )
                    verification_id = cursor.lastrowid
                    if association_id:
                        connection.execute("UPDATE signatures SET last_verified_at=?, last_verification_status=? WHERE id=?",
                                           (verified_at, "valid" if valid else "invalid", association_id))
    except FileNotFoundError:
        return failure("Public key not found. Generate or restore the signing key pair before verification.", 409)
    except PermissionError:
        return failure("A required local file could not be read because permission was denied.", 403)
    except ValueError as error:
        return failure(str(error))
    except OSError:
        current_app.logger.exception("Document verification failed while reading local files")
        return failure("A selected file could not be read. Check the local application log.", 500)
    except Exception:
        current_app.logger.exception("Verification could not be recorded")
        return failure("Verification could not be completed or recorded.", 500)
    message = "Digital signature is valid." if valid else "Digital signature is invalid."
    return jsonify(success=True, valid=valid, signature_valid=signature_valid, hash_match=hash_match,
                   key_match=key_match, message=message, explanation=explanation, file_name=file_name,
                   signed_file_name=payload["file_name"], file_size=file_size, signed_file_size=payload["file_size"],
                   current_hash=current_hash, signed_hash=signed_hash, algorithm="RSA-PSS",
                   hash_algorithm="SHA-256", key_size=2048, signature_created_at=payload["created_at"],
                   verified_at=verified_at, signature_id=association_id, verification_id=verification_id,
                   signing_location=signing_location, verification_location=verification_location), 200
