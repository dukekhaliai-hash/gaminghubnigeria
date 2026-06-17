from app import create_app, db
from app.models import User
import os

app = create_app()


@app.shell_context_processor
def make_shell_context():
    return {'db': db, 'User': User}


@app.cli.command('seed')
def seed():
    """Seed the database with a super admin account."""
    from app.models import User
    from werkzeug.security import generate_password_hash

    # Check if super admin exists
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
        print('Super Admin created:')
        print('  Email: admin@gaminghub.ng')
        print('  Password: Admin@123')
    else:
        print('Super Admin already exists.')


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)
