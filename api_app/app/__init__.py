from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException
from .config import Config
from .extensions import db, jwt, cache
from .utils.logging_config import configure_logging


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    configure_logging(app)

    db.init_app(app)
    jwt.init_app(app)
    cache.init_app(app)

    @jwt.unauthorized_loader
    def missing_token(reason):
        app.logger.warning("event=AUTH_DENIED reason=missing_or_invalid")
        return jsonify({"error": "Authentication required"}), 401

    @jwt.invalid_token_loader
    def invalid_token(reason):
        app.logger.warning("event=AUTH_DENIED reason=invalid_token")
        return jsonify({"error": "Invalid authentication token"}), 401

    @jwt.expired_token_loader
    def expired_token(header, payload):
        app.logger.warning("event=AUTH_DENIED reason=expired_token")
        return jsonify({"error": "Authentication token has expired"}), 401

    @app.errorhandler(401)
    def unauthorized(error):
        return jsonify({"error": "Authentication required or token expired"}), 401

    from .routes.auth import auth_bp
    from .routes.leaves import leaves_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(leaves_bp)

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        return jsonify({"error": error.description}), error.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        app.logger.error("Unhandled API error", exc_info=True)
        return jsonify({"error": "An unexpected server error occurred"}), 500

    with app.app_context():
        db.create_all()

    app.logger.info("API application started")
    return app
