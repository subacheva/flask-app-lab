import pytest

from app import create_app, db
from app.models import User


@pytest.fixture()
def app(tmp_path):
    application = create_app("testing")
    application.config.update(TESTING=True, WTF_CSRF_ENABLED=False, CASE_UPLOAD_FOLDER=str(tmp_path / "uploads"))
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def users(app):
    with app.app_context():
        first = User(username="detective", email="detective@example.com")
        first.set_password("secure-pass-1")
        second = User(username="reader", email="reader@example.com")
        second.set_password("secure-pass-2")
        admin = User(username="curator", email="curator@example.com", is_admin=True)
        admin.set_password("secure-pass-3")
        db.session.add_all([first, second, admin])
        db.session.commit()
        return {"detective": first.id, "reader": second.id, "curator": admin.id}


def login(client, email="detective@example.com", password="secure-pass-1"):
    client.post("/auth/logout")
    response = client.post("/auth/login", data={"email": email, "password": password}, follow_redirects=True)
    return response
