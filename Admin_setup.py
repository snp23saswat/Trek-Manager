import os
from werkzeug.security import generate_password_hash
from app import app
from models import db, User

with app.app_context():
    existing_admin = User.query.filter_by(role='admin').first()
    admin_password = os.environ.get('ADMIN_PASSWORD', 'adminpassword123')

    if existing_admin:
        # Ensure existing admin password is hashed if it was stored in plain text
        if not existing_admin.password.startswith(('scrypt:', 'pbkdf2:')):
            existing_admin.password = generate_password_hash(existing_admin.password)
            db.session.commit()
            print("Existing Admin password upgraded to hashed format!")
        else:
            print("An Admin is already in the database!")
    else:
        admin_user = User(
            User_name='superadmin',
            email='admin@trekking.com',
            password=generate_password_hash(admin_password),
            role='admin',
            is_approved=True
        )
        db.session.add(admin_user)
        db.session.commit()
        print("--- Admin user successfully created! ---")