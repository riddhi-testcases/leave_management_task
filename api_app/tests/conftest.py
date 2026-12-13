import pytest
from api_app.app import create_app
from api_app.app.extensions import db, cache
from api_app.app.models import Employee


class TestConfig:
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = "test-secret-key-at-least-32-characters"
    JWT_SECRET_KEY = "test-jwt-secret-key-at-least-32-characters"
    JWT_ACCESS_TOKEN_EXPIRES = 3600
    CACHE_TYPE = "SimpleCache"
    CACHE_DEFAULT_TIMEOUT = 60


@pytest.fixture
def app():
    application = create_app(TestConfig)
    with application.app_context():
        db.create_all()
        employee = Employee(full_name="Test Employee", email="employee@example.com", role="Employee")
        employee.set_password("employee-pass")
        admin = Employee(full_name="Test Admin", email="admin@example.com", role="Admin")
        admin.set_password("admin-pass")
        db.session.add_all([employee, admin])
        db.session.commit()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()
        cache.clear()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def employee(app):
    with app.app_context():
        return db.session.get(Employee, 1).to_dict()


@pytest.fixture
def admin(app):
    with app.app_context():
        return db.session.get(Employee, 2).to_dict()


def auth_header(client, email, password):
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.get_json()["access_token"]}
