from sqlalchemy.exc import IntegrityError
from api_app.app.extensions import db
from api_app.app.models import Employee


def test_successful_login(client):
    response = client.post("/api/auth/login", json={"email": "employee@example.com", "password": "employee-pass"})
    assert response.status_code == 200
    assert "access_token" in response.get_json()
    assert response.get_json()["user"]["role"] == "Employee"


def test_failed_login(client):
    response = client.post("/api/auth/login", json={"email": "employee@example.com", "password": "wrong"})
    assert response.status_code == 401
    assert "access_token" not in response.get_json()


def test_missing_login_fields(client):
    response = client.post("/api/auth/login", json={"email": ""})
    assert response.status_code == 400


def test_duplicate_employee_email_rejected(app):
    with app.app_context():
        duplicate = Employee(full_name="Duplicate", email="employee@example.com", role="Employee")
        duplicate.set_password("password")
        db.session.add(duplicate)
        try:
            db.session.commit()
            assert False, "Duplicate email was accepted"
        except IntegrityError:
            db.session.rollback()
        assert Employee.query.filter_by(email="employee@example.com").count() == 1


def test_normal_responses_do_not_expose_passwords_or_secrets(client):
    login = client.post("/api/auth/login", json={
        "email": "employee@example.com",
        "password": "employee-pass",
    })
    text = str(login.get_json()).lower()
    assert "password_hash" not in text
    assert "secret_key" not in text
    assert "access_token" in text

    headers = {
        "Authorization": "Bearer " + login.get_json()["access_token"],
    }
    leaves = client.get("/api/leaves", headers=headers)
    leaves_text = str(leaves.get_json()).lower()
    assert "password_hash" not in leaves_text
    assert "access_token" not in leaves_text
    assert "secret_key" not in leaves_text


def test_unexpected_api_error_returns_safe_response(app, client):
    app.config["PROPAGATE_EXCEPTIONS"] = False

    @app.get("/test/unexpected-error")
    def unexpected_error():
        raise RuntimeError("internal detail must not be returned")

    response = client.get("/test/unexpected-error")
    assert response.status_code == 500
    assert response.get_json() == {"error": "An unexpected server error occurred"}
    assert b"internal detail" not in response.data
