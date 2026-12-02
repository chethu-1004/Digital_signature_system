"""Hashing and document signing endpoints."""

import base64
import json
import os
import uuid
from zipfile import ZIP_DEFLATED, ZipFile
from datetime import datetime, timezone
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_from_directory

from ..crypto.hashing import sha256_file
from ..crypto.key_manager import key_fingerprint, load_private_key, load_public_key
from ..crypto.signer import sign_digest
from ..database import transaction
from ..utils.file_utils import signature_storage_name, staged_upload
from ..utils.geolocation import encode_location
from ..utils.pdf_signature import sign_pdf_with_visible_signature
from .common import failure, stage_settings, utc_now

signing_bp = Blueprint("signing", __name__)


@signing_bp.get("/health")
def health():
    return jsonify(success=True, status="ok", application="SignSecure")


@signing_bp.get("/dashboard/stats")
def dashboard_stats():
    from ..database import get_db
    row = get_db().execute(
        """SELECT COUNT(*) AS total,
           SUM(CASE WHEN last_verification_status='valid' THEN 1 ELSE 0 END) AS valid,
           SUM(CASE WHEN last_verification_status='invalid' THEN 1 ELSE 0 END) AS invalid
           FROM signatures"""
    ).fetchone()
    checks = get_db().execute("SELECT COUNT(*) AS total FROM verification_history").fetchone()["total"]
    return jsonify(success=True, total_signatures=row["total"], valid_signatures=row["valid"] or 0,
                   invalid_signatures=row["invalid"] or 0, verification_checks=checks)


@signing_bp.post("/hash")
def hash_upload():
    file_storage = request.files.get("file")
    directory, limit, chunk = stage_settings()
    try:
        with staged_upload(file_storage, directory, limit, chunk) as (path, size, name):
            digest = sha256_file(path, chunk)
    except ValueError as error:
        return failure(str(error))
    except OSError:
        current_app.logger.exception("Uploaded file could not be hashed")
        return failure("The selected file could not be read.", 500)
    return jsonify(success=True, file_name=name, file_size=size, sha256=digest)


@signing_bp.post("/sign")
def sign_document():
    try:
        private_key = load_private_key(current_app.config["PRIVATE_KEY_PATH"])
        public_key = load_public_key(current_app.config["PUBLIC_KEY_PATH"])
    except FileNotFoundError:
        return failure("Private key not found. Generate a key pair before signing.", 409)
    except (OSError, ValueError):
        return failure("The local key pair is unavailable or invalid. Generate a new pair.", 409)
    if private_key.public_key().public_numbers() != public_key.public_numbers():
        return failure("The local public and private keys do not match. Generate a new key pair before signing.", 409)

    file_storage = request.files.get("file")
    signing_location_json = encode_location(request.form.get("location"))
    signing_location = json.loads(signing_location_json) if signing_location_json else None
    directory, limit, chunk = stage_settings()
    signature_path = None
    signed_document_path = None
    pdf_temp_path = None
    bundle_path = None
    bundle_temp_path = None
    try:
        with staged_upload(file_storage, directory, limit, chunk) as (path, size, name):
            source_digest = sha256_file(path, chunk)
            expected_digest = request.form.get("expected_sha256", "").strip().lower()
            if expected_digest and expected_digest != source_digest:
                raise ValueError("The uploaded document differs from the file that was hashed. Select it again and retry.")

            embed_pdf_signature = request.form.get("embed_pdf_signature", "false").lower() == "true"
            signer_name = request.form.get("signer_name", "").strip()
            pdf_certificate_configured = bool(current_app.config.get("PDF_SIGNING_P12_PATH"))
            if embed_pdf_signature and Path(name).suffix.lower() != ".pdf":
                raise ValueError("An embedded PDF signature is available for PDF files only.")
            if embed_pdf_signature and not pdf_certificate_configured and (not signer_name or len(signer_name) > 64):
                raise ValueError("Enter a signer display name with 1 to 64 characters.")
            
            signature_id = str(uuid.uuid4())
            signed_name = name
            signed_size = size
            document_to_sign = path
            certificate_fingerprint = None
            if embed_pdf_signature:
                signed_name = f"{Path(name).stem[:160]}_SignSecure_{signature_id}.pdf"
                pdf_temp_path = Path(directory) / f"{uuid.uuid4().hex}.signed.pdf"
                pdf_signature_info = sign_pdf_with_visible_signature(
                    path,
                    pdf_temp_path,
                    current_app.config["PRIVATE_KEY_PATH"],
                    signer_name,
                    f"SignSecure_{signature_id.replace('-', '')[:16]}",
                    signing_location,
                    current_app.config.get("PDF_SIGNING_P12_PATH"),
                    current_app.config.get("PDF_SIGNING_P12_PASSWORD"),
                    current_app.config.get("PDF_SIGNING_CA_CHAIN_PATH"),
                )
                certificate_fingerprint = pdf_signature_info["certificate_fingerprint"]
                signer_name = pdf_signature_info["signer_name"]
                document_to_sign = pdf_temp_path
                signed_size = pdf_temp_path.stat().st_size
                if signed_size > limit:
                    raise ValueError("The digitally signed PDF exceeds the 50 MB limit.")

            digest_hex = sha256_file(document_to_sign, chunk)
            signature_bytes = sign_digest(private_key, bytes.fromhex(digest_hex))
            created_at = utc_now()
            signature_file = signature_storage_name(signed_name)
            payload = {
                "version": "1.0", "signature_id": signature_id,
                "file_name": signed_name, "file_size": signed_size, "sha256": digest_hex,
                "algorithm": "RSA-PSS", "hash_algorithm": "SHA-256", "key_algorithm": "RSA",
                "key_size": 2048, "key_fingerprint": key_fingerprint(public_key),
                "signature_encoding": "base64", "signature": base64.b64encode(signature_bytes).decode("ascii"),
                "created_at": created_at, "signing_location": signing_location,
            }
            if embed_pdf_signature:
                payload["pdf_embedded_signature"] = True
                payload["signer_name"] = signer_name
                payload["certificate_fingerprint"] = certificate_fingerprint
                payload["pdf_certificate_type"] = pdf_signature_info["certificate_type"]
            signature_path = Path(current_app.config["SIGNATURES_DIR"]) / signature_file
            temp_path = signature_path.with_name(f".{signature_path.name}.{uuid.uuid4().hex}.tmp")
            try:
                temp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                os.replace(temp_path, signature_path)
            finally:
                temp_path.unlink(missing_ok=True)
            if embed_pdf_signature:
                signed_document_path = Path(current_app.config["SIGNED_DOCUMENTS_DIR"]) / signed_name
                if signed_document_path.exists():
                    raise OSError("A signed PDF with this name already exists.")
                os.replace(pdf_temp_path, signed_document_path)
            bundle_path = Path(current_app.config["SIGNED_DOCUMENTS_DIR"]) / f"{signature_id}.zip"
            bundle_temp_path = bundle_path.with_name(f".{signature_id}.{uuid.uuid4().hex}.tmp")
            document_for_bundle = signed_document_path if embed_pdf_signature else path
            try:
                with ZipFile(bundle_temp_path, "x", compression=ZIP_DEFLATED) as bundle:
                    if embed_pdf_signature:
                        bundle.write(path, arcname=f"Original_{name}")
                    bundle.write(document_for_bundle, arcname=signed_name)
                    bundle.write(signature_path, arcname=signature_file)
                os.replace(bundle_temp_path, bundle_path)
            finally:
                bundle_temp_path.unlink(missing_ok=True)
            try:
                with transaction() as connection:
                    connection.execute(
                        """INSERT INTO signatures
                           (id, file_name, file_size, sha256, signature_file, algorithm, hash_algorithm,
                            key_size, key_fingerprint, created_at, signing_location_json)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",                        
                        (signature_id, signed_name, signed_size, digest_hex, signature_file, "RSA-PSS", "SHA-256", 2048,
                        payload["key_fingerprint"], created_at, signing_location_json),
                    )
            except Exception:
                signature_path.unlink(missing_ok=True)
                if signed_document_path:
                    signed_document_path.unlink(missing_ok=True)
                if bundle_path:
                    bundle_path.unlink(missing_ok=True)
                raise
    except ValueError as error:
        if signature_path:
            signature_path.unlink(missing_ok=True)
        if signed_document_path:
            signed_document_path.unlink(missing_ok=True)
        if bundle_path:
            bundle_path.unlink(missing_ok=True)
        if bundle_temp_path:
            bundle_temp_path.unlink(missing_ok=True)
        if pdf_temp_path:
            pdf_temp_path.unlink(missing_ok=True)
        return failure(str(error))
    except OSError:
        if signature_path:
            signature_path.unlink(missing_ok=True)
        if signed_document_path:
            signed_document_path.unlink(missing_ok=True)
        if bundle_path:
            bundle_path.unlink(missing_ok=True)
        if bundle_temp_path:
            bundle_temp_path.unlink(missing_ok=True)
        if pdf_temp_path:
            pdf_temp_path.unlink(missing_ok=True)
        current_app.logger.exception("Document signing failed")
        return failure("The document could not be signed or saved. Check local storage permissions.", 500)
    except Exception:
        if signature_path:
            signature_path.unlink(missing_ok=True)
        if signed_document_path:
            signed_document_path.unlink(missing_ok=True)
        if bundle_path:
            bundle_path.unlink(missing_ok=True)
        if bundle_temp_path:
            bundle_temp_path.unlink(missing_ok=True)
        if pdf_temp_path:
            pdf_temp_path.unlink(missing_ok=True)
        current_app.logger.exception("Signing database operation failed")
        return failure("The signature could not be recorded in local history.", 500)
    return jsonify(success=True, message="Document signed successfully.", signature_id=signature_id,
                   signature_file=signature_file, download_url=f"/api/signatures/{signature_file}",
                   file_name=signed_name, file_size=signed_size, source_sha256=source_digest,
                   sha256=digest_hex, pdf_signed=embed_pdf_signature, signer_name=signer_name if embed_pdf_signature else None,
                   certificate_fingerprint=certificate_fingerprint,
                   pdf_certificate_type=pdf_signature_info["certificate_type"] if embed_pdf_signature else None,
                   document_download_url=f"/api/signed-documents/{signed_name}" if embed_pdf_signature else None,
                   bundle_download_url=f"/api/signature-bundles/{signature_id}", bundle_file=f"SignSecure_{signature_id}.zip",
                   bundle_includes_original=embed_pdf_signature,
                   algorithm="RSA-PSS",
                   hash_algorithm="SHA-256", key_size=2048, created_at=created_at,
                   signing_location=signing_location), 201


@signing_bp.get("/signatures/<path:filename>")
def download_signature(filename):
    if Path(filename).name != filename or not filename.endswith(".sig"):
        return failure("Invalid signature filename.", 400)
    return send_from_directory(current_app.config["SIGNATURES_DIR"], filename, as_attachment=True, mimetype="application/json")


@signing_bp.get("/signed-documents/<path:filename>")
def download_signed_document(filename):
    if Path(filename).name != filename or "_SignSecure_" not in filename or not filename.lower().endswith(".pdf"):
        return failure("Invalid signed document filename.", 400)
    return send_from_directory(current_app.config["SIGNED_DOCUMENTS_DIR"], filename, as_attachment=True, mimetype="application/pdf")


@signing_bp.get("/signature-bundles/<signature_id>")
def download_signature_bundle(signature_id):
    try:
        normalized_id = str(uuid.UUID(signature_id))
    except (ValueError, AttributeError):
        return failure("Invalid signature bundle ID.", 400)
    bundle_name = f"{normalized_id}.zip"
    bundle_path = Path(current_app.config["SIGNED_DOCUMENTS_DIR"]) / bundle_name
    if not bundle_path.is_file():
        return failure("Signature bundle not found.", 404)
    return send_from_directory(
        current_app.config["SIGNED_DOCUMENTS_DIR"],
        bundle_name,
        as_attachment=True,
        download_name=f"SignSecure_{normalized_id}.zip",
        mimetype="application/zip",
    )
