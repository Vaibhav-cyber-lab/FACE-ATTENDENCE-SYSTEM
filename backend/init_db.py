import os
from app import app
from extensions import db
from models import User

with app.app_context():
    db.create_all()
    username = os.getenv("ADMIN_USERNAME", "admin")
    password = os.getenv("ADMIN_PASSWORD")
    user = User.query.filter_by(username=username).first()
    if not user:
        if not password:
            raise SystemExit("Set ADMIN_PASSWORD in backend/.env before creating the first admin account")
        user = User(username=username, role="admin")
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        print(f"Created administrator account: {username}")
    else:
        print(f"Administrator account already exists: {username}")
    print("Database tables initialized.")
