import client_app.app.routes as routes
from client_app.app import create_app


def test_login_page(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert b"Sign in" in response.data


def test_unauthenticated_employee_page_redirects(client):
    response = client.get("/employee/dashboard")
    assert response.status_code == 302
    assert "/login" in response.location


def test_unauthenticated_admin_page_redirects(client):
    response = client.get("/admin/dashboard")
    assert response.status_code == 302
    assert "/login" in response.location


def test_authenticated_employee_route(client):
    with client.session_transaction() as session:
        session["access_token"] = "test-token"
        session["user"] = {"id": 1, "full_name": "Test", "role": "Employee"}
    response = client.get("/employee/dashboard")
    assert response.status_code == 200


def test_logout_clears_session_and_redirects(client):
    with client.session_transaction() as session:
        session["access_token"] = "test-token"
        session["user"] = {"id": 1, "role": "Employee"}
    response = client.post("/logout")
    assert response.status_code == 200
    with client.session_transaction() as session:
        assert "access_token" not in session
        assert "user" not in session
    protected = client.get("/employee/dashboard")
    assert protected.status_code == 302
    assert "/login" in protected.location


def test_expired_api_session_is_cleared_and_protected_page_redirects(client, monkeypatch):
    class ExpiredResponse:
        status_code = 401
        content = b'{"error":"Authentication token has expired"}'

        def json(self):
            return {"error": "Authentication token has expired"}

    monkeypatch.setattr(routes.requests, "request", lambda *args, **kwargs: ExpiredResponse())
    with client.session_transaction() as session:
        session["access_token"] = "expired-test-token"
        session["user"] = {"id": 1, "full_name": "Test", "role": "Employee"}

    response = client.get("/client/leaves")
    assert response.status_code == 401
    assert response.get_json()["error"] == "Authentication token has expired"
    with client.session_transaction() as session:
        assert "access_token" not in session
        assert "user" not in session
    protected = client.get("/employee/dashboard")
    assert protected.status_code == 302
    assert "/login" in protected.location


def test_ajax_login_stores_only_server_session(client, monkeypatch):
    monkeypatch.setattr(routes, "api_request", lambda method, path, json=None: (
        {"access_token": "jwt-token-value", "user": {"id": 1, "full_name": "Test", "role": "Employee"}},
        200,
    ))
    response = client.post("/client/login", json={"email": "employee@example.com", "password": "test"})
    assert response.status_code == 200
    with client.session_transaction() as session:
        assert session["access_token"] == "jwt-token-value"
    assert b"jwt-token-value" not in response.data


def test_state_changing_route_rejects_missing_csrf_token(tmp_path):
    protected_app = create_app({
        "TESTING": True,
        "WTF_CSRF_ENABLED": True,
        "SESSION_FILE_DIR": str(tmp_path),
    })
    response = protected_app.test_client().post("/logout")
    assert response.status_code == 400
