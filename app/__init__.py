import os
from pathlib import Path

from flask import Flask, render_template

from app.config import config_by_name
from app.extensions import csrf, db, login_manager, mail, migrate, socketio


def create_app(config_name=None):
    config_name = config_name or os.environ.get("APP_CONFIG", "development")
    config_class = config_by_name.get(config_name)
    if config_class is None:
        raise ValueError(f"Unknown application configuration: {config_name}")

    application = Flask(__name__, instance_relative_config=True)
    application.config.from_object(config_class)
    Path(application.instance_path).mkdir(parents=True, exist_ok=True)

    db.init_app(application)
    migrate.init_app(application, db)
    login_manager.init_app(application)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Увійдіть, щоб продовжити."
    login_manager.login_message_category = "warning"
    mail.init_app(application)
    csrf.init_app(application)
    socketio.init_app(application, message_queue=application.config.get("SOCKETIO_MESSAGE_QUEUE"))
    Path(application.config["CASE_UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    from app import views
    from app.posts import posts_bp
    from app.products import products_bp
    from app.users import users_bp
    from app.posts import models as post_models
    from app.products import models as product_models
    from app.auth import auth_bp
    from app.social import social_bp
    from app.admin import admin_bp
    from app.api import api_bp
    from app.notifications import notifications_bp
    from app import models

    views.register_main_routes(application)
    application.register_blueprint(users_bp, url_prefix="/users")
    application.register_blueprint(products_bp)
    application.register_blueprint(posts_bp)
    application.register_blueprint(auth_bp, url_prefix="/auth")
    application.register_blueprint(social_bp)
    application.register_blueprint(admin_bp, url_prefix="/admin")
    application.register_blueprint(api_bp, url_prefix="/api")
    application.register_blueprint(notifications_bp, url_prefix="/notifications")

    @application.cli.command("seed-demo")
    def seed_demo_command():
        from scripts.seed_demo import seed_demo
        seed_demo()

    from app.realtime import register_socket_events
    register_socket_events()

    @application.context_processor
    def inject_site_context():
        from flask_login import current_user
        from app.models import Notification
        unread = 0
        recent = []
        if current_user.is_authenticated:
            unread = db.session.query(Notification).filter_by(user_id=current_user.id, is_read=False).count()
            recent = db.session.query(Notification).filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).limit(4).all()
        return {"unread_notification_count": unread, "recent_notifications": recent}

    @application.errorhandler(404)
    def page_not_found(error):
        return render_template("404.html", title="Сторінку не знайдено"), 404

    @application.errorhandler(413)
    def upload_too_large(error):
        return "Файл завеликий. Максимальний розмір — 2 МБ.", 413

    @application.before_request
    def reject_blocked_users():
        from flask import abort
        from flask_login import current_user, logout_user
        if current_user.is_authenticated and current_user.is_blocked:
            logout_user()
            abort(403)

    @application.errorhandler(403)
    def forbidden(error):
        return render_template("403.html", title="Доступ обмежено"), 403

    @application.errorhandler(500)
    def server_error(error):
        db.session.rollback()
        application.logger.exception("Unhandled application error")
        return render_template("500.html", title="Помилка сервера"), 500

    return application


app = create_app()
