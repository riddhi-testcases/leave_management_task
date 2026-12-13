def auth_header(client, email, password):
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.get_json()["access_token"]}


def test_create_leave(client, app):
    headers = auth_header(client, "employee@example.com", "employee-pass")
    response = client.post("/api/leaves", headers=headers, json={
        "leave_type": "Casual",
        "start_date": "2026-01-10",
        "end_date": "2026-01-12",
        "reason": "Family event",
    })
    assert response.status_code == 201
    assert response.get_json()["leave_request"]["status"] == "Pending"


def test_list_leave(client):
    headers = auth_header(client, "employee@example.com", "employee-pass")
    response = client.get("/api/leaves", headers=headers)
    assert response.status_code == 200
    assert "leave_requests" in response.get_json()


def test_missing_required_fields(client):
    headers = auth_header(client, "employee@example.com", "employee-pass")
    response = client.post("/api/leaves", headers=headers, json={"leave_type": "Casual"})
    assert response.status_code == 400


def test_invalid_date_range(client):
    headers = auth_header(client, "employee@example.com", "employee-pass")
    response = client.post("/api/leaves", headers=headers, json={
        "leave_type": "Casual", "start_date": "2026-02-10",
        "end_date": "2026-02-09", "reason": "Test",
    })
    assert response.status_code == 400


def test_invalid_status_filter(client):
    headers = auth_header(client, "admin@example.com", "admin-pass")
    response = client.get("/api/leaves?status=Unknown", headers=headers)
    assert response.status_code == 400


def test_admin_filter_by_employee_and_date(client):
    employee_headers = auth_header(client, "employee@example.com", "employee-pass")
    client.post("/api/leaves", headers=employee_headers, json={
        "leave_type": "Casual", "start_date": "2026-03-10",
        "end_date": "2026-03-12", "reason": "Test",
    })
    admin_headers = auth_header(client, "admin@example.com", "admin-pass")
    response = client.get("/api/leaves?employee_id=1&status=Pending&date_from=2026-03-01&date_to=2026-03-31", headers=admin_headers)
    assert response.status_code == 200
    assert len(response.get_json()["leave_requests"]) == 1
