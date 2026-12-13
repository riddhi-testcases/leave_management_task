import os
from pathlib import Path
from flask import Flask, jsonify
from flask_wtf import CSRFProtect
from flask_session import Session
from cachelib.file import FileSystemCache
from dotenv import load_dotenv
from .logging_config import configure_logging

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

csrf = CSRFProtect()


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.getenv("CLIENT_SECRET_KEY", "development-client-secret-change-me"),
        SESSION_PERMANENT=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("HTTPS_ENABLED", "false").lower() == "true",
        API_BASE_URL=os.getenv("API_BASE_URL", "http://127.0.0.1:5001"),
        WTF_CSRF_TIME_LIMIT=None,
    )
    if test_config:
        app.config.update(test_config)
    configure_logging(app)
    session_dir = app.config.get("SESSION_FILE_DIR") or os.path.join(
        os.path.dirname(os.path.dirname(__file__)), "flask_sessions"
    )
    app.config["SESSION_TYPE"] = "cachelib"
    app.config["SESSION_CACHELIB"] = FileSystemCache(session_dir)
    Session(app)
    csrf.init_app(app)

    from .routes import client_bp
    app.register_blueprint(client_bp)
    app.logger.info("Client application started")

    @app.errorhandler(500)
    def server_error(error):
        app.logger.error("Unexpected client error", exc_info=True)
        return jsonify({"error": "An unexpected server error occurred"}), 500
    return app
