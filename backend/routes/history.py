"""Signature and verification history endpoints."""

from flask import Blueprint, jsonify, request

from ..database import get_db, transaction
from ..utils.geolocation import decode_location
from .common import failure

history_bp = Blueprint("history", __name__)


def _with_locations(row, fields):
    item = dict(row)
    for stored_field, output_field in fields:
        item[output_field] = decode_location(item.pop(stored_field, None))
    return item


@history_bp.get("/history")
def list_history():
    status = request.args.get("status", "all").lower()
    if status not in {"all", "valid", "invalid"}:
        return failure("Status filter must be all, valid, or invalid.")
    query = "SELECT * FROM signatures"
    args = []
    if status != "all":
        query += " WHERE last_verification_status=?"
        args.append(status)
    query += " ORDER BY created_at DESC"
    rows = get_db().execute(query, args).fetchall()
    attempts_query = "SELECT * FROM verification_history WHERE signature_id IS NULL"
    attempts_args = []
    if status != "all":
        attempts_query += " AND result=?"
        attempts_args.append(status)
    attempts_query += " ORDER BY verified_at DESC"
    attempts = get_db().execute(attempts_query, attempts_args).fetchall()
    return jsonify(success=True, items=[
        _with_locations(row, [("signing_location_json", "signing_location")]) for row in rows
     ], attempts=[_with_locations(row, [
        ("signing_location_json", "signing_location"),
        ("verification_location_json", "verification_location"),
    ]) for row in attempts])


@history_bp.delete("/history")
def clear_history():
    """Delete all signature records and verification attempts from local history."""
    with transaction() as connection:
        verification_count = connection.execute("DELETE FROM verification_history").rowcount
        signature_count = connection.execute("DELETE FROM signatures").rowcount
    return jsonify(
        success=True,
        deleted={
            "signatures": signature_count,
            "verification_checks": verification_count,
        },
    )


@history_bp.get("/history/<signature_id>")
def get_history_item(signature_id):
    row = get_db().execute("SELECT * FROM signatures WHERE id=?", (signature_id,)).fetchone()
    if row is None:
        return failure("Signature record not found.", 404)
    verifications = get_db().execute(
        "SELECT * FROM verification_history WHERE signature_id=? ORDER BY verified_at DESC LIMIT 20", (signature_id,)
    ).fetchall()
    return jsonify(
        success=True,
        item=_with_locations(row, [("signing_location_json", "signing_location")]),
        verifications=[_with_locations(item, [
            ("signing_location_json", "signing_location"),
            ("verification_location_json", "verification_location"),
        ]) for item in verifications],
    )
