"""Shared route helpers."""

from datetime import datetime, timezone

from flask import current_app, jsonify


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def failure(message, status=400):
    return jsonify(success=False, error=message), status


def stage_settings():
    return current_app.config["UPLOADS_DIR"], current_app.config["MAX_UPLOAD_BYTES"], current_app.config.get("UPLOAD_CHUNK_BYTES", 1024 * 1024)
