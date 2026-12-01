import pytest
from app import create_app
from extensions import db
from models import User


@pytest.fixture()
def app(tmp_path):
    db_file = tmp_path / "test.db"
    app = create_app({"TESTING": True, "WTF_CSRF_ENABLED": False,
                      "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
                      "SECRET_KEY": "test-secret", "CORS_ORIGINS": ["http://localhost:5173"]})
    with app.app_context():
        db.create_all()
        admin = User(username="admin", role="admin")
        admin.set_password("TestPassword123")
        db.session.add(admin)
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()
