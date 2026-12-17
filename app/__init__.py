import os
import tempfile

from flask import Flask, render_template
from werkzeug.middleware.proxy_fix import ProxyFix
from config import config_by_name
from app.extensions import db, login_manager, csrf
from app.models import User, Notification


def create_app(config_name: str | None = None) -> Flask:
    if config_name is None:
        config_name = os.environ.get("FLASK_ENV", "default")

    app_dir = os.path.dirname(os.path.abspath(__file__))
    template_dir = os.path.join(app_dir, "templates")
    static_dir = os.path.join(app_dir, "static")

    is_vercel = os.environ.get("VERCEL") == "1" or bool(os.environ.get("VERCEL_ENV"))

    # Vercel has a read-only application filesystem; use /tmp for instance files.
    flask_kwargs = {
        "template_folder": template_dir,
        "static_folder": static_dir,
        "instance_relative_config": True,
    }
    if is_vercel:
        flask_kwargs["instance_path"] = os.path.join(
            tempfile.gettempdir(), "campussync_instance"
        )

    app = Flask(__name__, **flask_kwargs)

    selected_cfg = config_by_name.get(config_name, config_by_name["default"])
    if hasattr(selected_cfg, "validate"):
        selected_cfg.validate()

    app.config.from_object(selected_cfg)

    if not app.config.get("TESTING"):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    os.makedirs(app.instance_path, exist_ok=True)

    upload_folder = app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_folder, exist_ok=True)
    for sub in ("banners", "avatars", "qr"):
        os.makedirs(os.path.join(upload_folder, sub), exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    # Context processors
    @app.context_processor
    def inject_globals():
        from flask_login import current_user

        unread_count = 0
        recent_notifications = []

        if current_user.is_authenticated:
            unread_count = Notification.query.filter_by(
                user_id=current_user.id, is_read=False
            ).count()

            recent_notifications = (
                Notification.query.filter_by(user_id=current_user.id)
                .order_by(Notification.created_at.desc())
                .limit(5)
                .all()
            )

        return {
            "unread_notifications_count": unread_count,
            "recent_notifications": recent_notifications,
        }

    # Register blueprints
    from app.routes.public import public_bp
    from app.routes.auth import auth_bp
    from app.routes.student import student_bp
    from app.routes.organization import org_bp
    from app.routes.admin import admin_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(student_bp, url_prefix="/student")
    app.register_blueprint(org_bp, url_prefix="/organization")
    app.register_blueprint(admin_bp, url_prefix="/admin")

    # Error handlers
    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    # Create missing tables safely; seed demo data only in development
    with app.app_context():
        db.create_all()

        if app.config.get("DEBUG") and not app.config.get("TESTING"):
            from app.utils.seed import seed_database

            seed_database()

    return app
