"""Key status, generation, and public-key export endpoints."""

from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file

from ..crypto.key_manager import generate_key_pair, key_fingerprint, load_private_key, load_public_key, public_key_pem
from .common import failure

keys_bp = Blueprint("keys", __name__)


@keys_bp.get("/status")
def key_status():
    private_path = Path(current_app.config["PRIVATE_KEY_PATH"])
    public_path = Path(current_app.config["PUBLIC_KEY_PATH"])
    private_available = private_path.is_file()
    public_available = public_path.is_file()
    valid_pair = False
    fingerprint = None
    if private_available and public_available:
        try:
            private = load_private_key(private_path)
            public = load_public_key(public_path)
            valid_pair = private.public_key().public_numbers() == public.public_numbers()
            if valid_pair:
                fingerprint = key_fingerprint(public)
        except (OSError, ValueError, TypeError):
            valid_pair = False
    return jsonify(success=True, private_key_available=private_available, public_key_available=public_available,
                   pair_valid=valid_pair, algorithm="RSA", key_size=2048,
                   private_location="Protected local storage", public_location="Local storage",
                   fingerprint=fingerprint,
                   pdf_signing_certificate_configured=bool(current_app.config.get("PDF_SIGNING_P12_PATH")),
                   pdf_signing_certificate_available=bool(
                       current_app.config.get("PDF_SIGNING_P12_PATH")
                       and Path(current_app.config["PDF_SIGNING_P12_PATH"]).expanduser().is_file()
                   ))


@keys_bp.post("/generate")
def generate_keys():
    body = request.get_json(silent=True) or {}
    private_path = Path(current_app.config["PRIVATE_KEY_PATH"])
    public_path = Path(current_app.config["PUBLIC_KEY_PATH"])
    if private_path.exists() or public_path.exists():
        if body.get("confirm") is not True:
            return failure("A key pair already exists. Confirm replacement to continue; older signatures will require their original public key.", 409)
    try:
        _private, public = generate_key_pair(private_path, public_path)
    except OSError:
        current_app.logger.exception("Key pair could not be saved")
        return failure("The key pair could not be saved. Check local key-folder permissions.", 500)
    return jsonify(success=True, message="RSA-2048 key pair generated successfully.",
                   key_size=2048, fingerprint=key_fingerprint(public))


@keys_bp.get("/public")
def get_public_key():
    try:
        public = load_public_key(current_app.config["PUBLIC_KEY_PATH"])
    except FileNotFoundError:
        return failure("Public key not found. Generate a key pair first.", 404)
    except (OSError, ValueError):
        return failure("The stored public key could not be read.", 500)
    return jsonify(success=True, public_key=public_key_pem(public).decode("ascii"),
                   key_size=2048, fingerprint=key_fingerprint(public))


@keys_bp.get("/public/download")
def download_public_key():
    try:
        load_public_key(current_app.config["PUBLIC_KEY_PATH"])
    except FileNotFoundError:
        return failure("Public key not found. Generate a key pair first.", 404)
    except (OSError, ValueError):
        return failure("The stored public key could not be read.", 500)
    return send_file(current_app.config["PUBLIC_KEY_PATH"], as_attachment=True, download_name="signsecure_public_key.pem", mimetype="application/x-pem-file")
