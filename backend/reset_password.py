from app import app
from extensions import db
from models import User

with app.app_context():
    user = User.query.filter_by(username="admin").first()
    if user:
        user.set_password("FaceAdmin@2026")
        db.session.commit()
        print("Admin password reset successfully!")
    else:
        print("Admin user not found!")
