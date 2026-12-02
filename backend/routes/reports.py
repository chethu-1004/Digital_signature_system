"""Local JSON and text verification report generation."""

import json
import uuid
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_from_directory

from ..database import get_db
from ..utils.geolocation import decode_location
from .common import failure

reports_bp = Blueprint("reports", __name__)


@reports_bp.post("/generate")
def generate_report():
    body = request.get_json(silent=True) or {}
    verification_id = body.get("verification_id")
    if type(verification_id) is not int or verification_id <= 0:
        return failure("A completed verification ID is required to generate a report.")
    row = get_db().execute(
        """SELECT v.*, s.signature_file FROM verification_history v
           LEFT JOIN signatures s ON s.id=v.signature_id WHERE v.id=?""", (verification_id,)
    ).fetchone()
    if row is None:
        return failure("Verification record not found.", 404)
    report = {
        "application": "SignSecure — Digital Signature & Document Integrity Platform",
        "file_name": row["file_name"], "signed_file_name": row["signed_file_name"],
        "file_size_bytes": row["file_size"], "sha256": row["signed_hash"],
        "signed_sha256": row["signed_hash"], "current_sha256": row["current_hash"],
        "hash_match": row["current_hash"] == row["signed_hash"],
        "key_size": row["key_size"], "signature_algorithm": "RSA-PSS", "hash_algorithm": "SHA-256",
        "signature_timestamp": row["signature_created_at"], "verification_timestamp": row["verified_at"],
        "verification_result": row["result"].upper(), "explanation": row["explanation"],
        "signature_recorded_locally": row["signature_id"] is not None,
        "signing_location": decode_location(row["signing_location_json"]),
        "verification_location": decode_location(row["verification_location_json"]),
        "location_note": "Browser-reported coordinates are descriptive metadata and are not included in the RSA signature.",
    }
    report_id = uuid.uuid4().hex
    base_name = f"verification_report_{report_id}"
    directory = Path(current_app.config["REPORTS_DIR"])
    try:
        (directory / f"{base_name}.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        labels = {
            "application": "Application", "file_name": "Uploaded file", "signed_file_name": "Signed file name",
            "file_size_bytes": "File size (bytes)", "sha256": "SHA-256", "signed_sha256": "Signed SHA-256",
            "current_sha256": "Current SHA-256", "hash_match": "Hash match", "key_size": "RSA key size",
            "signature_algorithm": "Signature algorithm", "hash_algorithm": "Hash algorithm",
            "signature_timestamp": "Signature timestamp", "verification_timestamp": "Verification timestamp",
            "verification_result": "Verification result", "explanation": "Explanation",
            "signature_recorded_locally": "Matched local signature record",
            "signing_location": "Browser-reported signing location",
            "verification_location": "Browser-reported verification location",
            "location_note": "Location note",
        }
        def printable(value):
            if isinstance(value, dict) and "latitude" in value and "longitude" in value:
                accuracy = value.get("accuracy_m")
                suffix = f" (accuracy ±{accuracy:g} m)" if isinstance(accuracy, (int, float)) else ""
                return f"{value['latitude']}, {value['longitude']}{suffix}"
            return "Not captured" if value is None else str(value)

        text_report = "SIGNSECURE VERIFICATION REPORT\n" + "=" * 34 + "\n\n" + "\n".join(
            f"{label}: {printable(report[key])}" for key, label in labels.items()
        ) + "\n"
        (directory / f"{base_name}.txt").write_text(text_report, encoding="utf-8")
    except OSError:
        current_app.logger.exception("Verification report could not be saved")
        return failure("The report could not be saved. Check local reports-folder permissions.", 500)
    return jsonify(success=True, report=report,
                   json_url=f"/api/reports/{base_name}.json", text_url=f"/api/reports/{base_name}.txt"), 201


@reports_bp.get("/<path:filename>")
def download_report(filename):
    if Path(filename).name != filename or not filename.startswith("verification_report_") or Path(filename).suffix not in {".json", ".txt"}:
        return failure("Invalid report filename.", 400)
    return send_from_directory(current_app.config["REPORTS_DIR"], filename, as_attachment=True)
