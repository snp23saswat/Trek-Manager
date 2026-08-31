from app import app
from models import db, User

with app.app_context():
    
    existing_admin = User.query.filter_by(role='admin').first()
    
    if existing_admin:
        print("An Admin is already in the database!")
    else:
        admin_user = User(
            User_name='superadmin', 
            email='admin@trekking.com', 
            password='adminpassword123', 
            role='admin',
            is_approved=True 
        )
        
        db.session.add(admin_user)
        db.session.commit()
        
        print("--- DEBUG: Admin VIP successfully injected into the database! ---")