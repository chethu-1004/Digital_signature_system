"""API blueprint registration."""

from .history import history_bp
from .keys import keys_bp
from .reports import reports_bp
from .signing import signing_bp
from .verification import verification_bp


def register_routes(app):
    app.register_blueprint(keys_bp, url_prefix="/api/keys")
    app.register_blueprint(signing_bp, url_prefix="/api")
    app.register_blueprint(verification_bp, url_prefix="/api")
    app.register_blueprint(history_bp, url_prefix="/api")
    app.register_blueprint(reports_bp, url_prefix="/api/reports")
