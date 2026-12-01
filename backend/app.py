from flask import Flask, jsonify
from flask_cors import CORS
from flask_login import current_user
from config import Config
from extensions import db, migrate, login_manager, csrf, limiter


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = None
    login_manager.session_protection = "strong"

    @login_manager.unauthorized_handler
    def unauthorized():
        return jsonify(success=False, message="Authentication required"), 401

    csrf.init_app(app)
    limiter.init_app(app)
    CORS(
        app,
        supports_credentials=True,
        origins=app.config["CORS_ORIGINS"],
        allow_headers=["Content-Type", "X-CSRFToken"],
        methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    )

    @login_manager.user_loader
    def load_user(user_id):
        from models import User

        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    from routes.auth import auth_bp
    from routes.students import students_bp
    from routes.classes import classes_bp
    from routes.attendance import attendance_bp
    from routes.dashboard import dashboard_bp
    from routes.reports import reports_bp
    from routes.faces import faces_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(students_bp, url_prefix="/api/students")
    app.register_blueprint(classes_bp, url_prefix="/api/classes")
    app.register_blueprint(attendance_bp, url_prefix="/api/attendance")
    app.register_blueprint(dashboard_bp, url_prefix="/api/dashboard")
    app.register_blueprint(reports_bp, url_prefix="/api/reports")
    app.register_blueprint(faces_bp, url_prefix="/api/faces")

    @app.get("/api/health")
    def health():
        return jsonify(
            success=True, status="healthy", message="Face Attendance API is running"
        )

    @app.get("/")
    def home():
        return jsonify(
            name="Face Attendance System API",
            health="/api/health",
            frontend="Run the Vite frontend on port 5173",
        )

    @app.errorhandler(400)
    def bad_request(error):
        return (
            jsonify(
                success=False, message=getattr(error, "description", "Bad request")
            ),
            400,
        )

    @app.errorhandler(413)
    def too_large(_error):
        return jsonify(success=False, message="Upload is too large"), 413

    @app.errorhandler(404)
    def not_found(_error):
        return jsonify(success=False, message="Resource not found"), 404

    @app.errorhandler(500)
    def server_error(_error):
        db.session.rollback()
        app.logger.exception("Unhandled application error")
        return jsonify(success=False, message="Internal server error"), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=app.config.get("DEBUG", False))
