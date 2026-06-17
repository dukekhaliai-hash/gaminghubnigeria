import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from config import Config
from flask_wtf.csrf import CSRFProtect

db = SQLAlchemy()
login_manager = LoginManager()

@login_manager.user_loader
def load_user(user_id):
    from app.models import User
    return User.query.get(int(user_id))

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)

    # CSRF Protection (provides csrf_token() in templates)
    csrf = CSRFProtect(app)

    # Login configuration
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'info'
    login_manager.remember_cookie_duration = app.config['REMEMBER_COOKIE_DURATION']

    # Ensure upload folder exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Register blueprints
    from app.routes.auth import bp as auth_bp
    from app.routes.main import bp as main_bp
    from app.routes.admin import bp as admin_bp
    from app.routes.super_admin import bp as super_admin_bp
    from app.routes.api import bp as api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(super_admin_bp, url_prefix='/super-admin')
    app.register_blueprint(api_bp, url_prefix='/api')

    # Error handlers
    from app.routes.main import not_found_error, internal_error
    app.register_error_handler(404, not_found_error)
    app.register_error_handler(500, internal_error)

    # Create database tables and seed super admin
    with app.app_context():
        db.create_all()
        seed_super_admin()

    return app


def seed_super_admin():
    """Seed super admin if not exists."""
    from app.models import User
    from werkzeug.security import generate_password_hash

    admin = User.query.filter_by(email='admin@gaminghub.ng').first()
    if not admin:
        admin = User(
            username='SuperAdmin',
            email='admin@gaminghub.ng',
            password_hash=generate_password_hash('Admin@123'),
            role='super_admin',
            game='Mobile Legends',
            bio='Platform Administrator',
            roses=999999,
            is_blocked=False
        )
        db.session.add(admin)
        db.session.commit()
        print('Super Admin seeded: admin@gaminghub.ng / Admin@123')
