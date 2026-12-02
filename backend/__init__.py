"""Flask application factory for SignSecure."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import Flask, jsonify, send_from_directory
from werkzeug.exceptions import HTTPException

from .config import Config
from .database import init_db
from .routes import register_routes


def create_app(test_config=None):
    """Create and configure the local Flask application."""
    app = Flask(__name__, static_folder=None)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    for setting in ("DATA_DIR", "KEYS_DIR", "SIGNATURES_DIR", "SIGNED_DOCUMENTS_DIR", "REPORTS_DIR", "UPLOADS_DIR"):
        Path(app.config[setting]).mkdir(parents=True, exist_ok=True)
    app.config["MAX_CONTENT_LENGTH"] = app.config.get("MAX_UPLOAD_BYTES", 50 * 1024 * 1024) + 2 * 1024 * 1024

    log_path = Path(app.config["DATA_DIR"]) / "signsecure.log"
    if not app.testing and not any(getattr(handler, "baseFilename", None) == str(log_path) for handler in app.logger.handlers):
        handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        handler.setLevel(logging.WARNING)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        app.logger.addHandler(handler)
        app.logger.setLevel(logging.INFO)

    init_db(app)
    register_routes(app)

    @app.get("/")
    def index():
        return send_from_directory(Path(app.root_path).parent / "frontend", "index.html")

    @app.get("/assets/<path:filename>")
    def frontend_assets(filename):
        return send_from_directory(Path(app.root_path).parent / "frontend", filename)

    @app.errorhandler(413)
    def too_large(_error):
        return jsonify(success=False, error="The upload exceeds the 50 MB file limit."), 413

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify(success=False, error="The requested resource was not found."), 404

    @app.errorhandler(HTTPException)
    def http_error(error):
        message = "The request could not be completed."
        if error.code == 405:
            message = "This HTTP method is not supported for the requested endpoint."
        return jsonify(success=False, error=message), error.code

    @app.errorhandler(Exception)
    def unexpected_error(error):
        app.logger.exception("Unhandled application error", exc_info=error)
        return jsonify(success=False, error="The request could not be completed. Check the local application log for details."), 500

    return app
