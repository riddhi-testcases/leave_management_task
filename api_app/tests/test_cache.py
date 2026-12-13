from api_app.app.extensions import cache
from api_app.app.extensions import db
from api_app.app.models import Employee


def auth_header(client, email, password):
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.get_json()["access_token"]}


def test_cache_refreshed_after_create(client):
    headers = auth_header(client, "employee@example.com", "employee-pass")
    before = client.get("/api/leaves", headers=headers)
    assert before.status_code == 200
    assert len(before.get_json()["leave_requests"]) == 0
    created = client.post("/api/leaves", headers=headers, json={
        "leave_type": "Casual", "start_date": "2026-08-10",
        "end_date": "2026-08-11", "reason": "Cache test",
    })
    assert created.status_code == 201
    after = client.get("/api/leaves", headers=headers)
    assert len(after.get_json()["leave_requests"]) == 1


def test_employee_cache_isolated_by_id(app, client):
    with app.app_context():
        second_employee = Employee(
            full_name="Second Employee",
            email="second@example.com",
            role="Employee",
        )
        second_employee.set_password("second-pass")
        db.session.add(second_employee)
        db.session.commit()

    employee_headers = auth_header(client, "employee@example.com", "employee-pass")
    first_request = client.post("/api/leaves", headers=employee_headers, json={
        "leave_type": "Casual",
        "start_date": "2026-09-10",
        "end_date": "2026-09-11",
        "reason": "First employee request",
    })
    assert first_request.status_code == 201

    second_headers = auth_header(client, "second@example.com", "second-pass")
    second_request = client.post("/api/leaves", headers=second_headers, json={
        "leave_type": "Sick",
        "start_date": "2026-09-12",
        "end_date": "2026-09-13",
        "reason": "Second employee request",
    })
    assert second_request.status_code == 201

    first_list = client.get("/api/leaves", headers=employee_headers).get_json()["leave_requests"]
    second_list = client.get("/api/leaves", headers=second_headers).get_json()["leave_requests"]
    assert [item["id"] for item in first_list] == [first_request.get_json()["leave_request"]["id"]]
    assert [item["id"] for item in second_list] == [second_request.get_json()["leave_request"]["id"]]

    admin_headers = auth_header(client, "admin@example.com", "admin-pass")
    admin_list = client.get("/api/leaves", headers=admin_headers)
    assert admin_list.status_code == 200
    assert {
        item["id"] for item in admin_list.get_json()["leave_requests"]
    } == {
        first_request.get_json()["leave_request"]["id"],
        second_request.get_json()["leave_request"]["id"],
    }


def test_create_update_delete_and_decision_invalidate_cache(client):
    employee_headers = auth_header(client, "employee@example.com", "employee-pass")
    list_before = client.get("/api/leaves", headers=employee_headers)
    assert list_before.status_code == 200

    created = client.post("/api/leaves", headers=employee_headers, json={
        "leave_type": "Casual", "start_date": "2026-10-10",
        "end_date": "2026-10-11", "reason": "Cache mutation",
    })
    leave_id = created.get_json()["leave_request"]["id"]
    assert client.get("/api/leaves", headers=employee_headers).get_json()["leave_requests"]

    assert client.patch("/api/leaves/%s" % leave_id, headers=employee_headers,
                        json={"reason": "Cache update"}).status_code == 200
    assert client.get("/api/leaves", headers=employee_headers).get_json()["leave_requests"][0]["reason"] == "Cache update"

    admin_headers = auth_header(client, "admin@example.com", "admin-pass")
    assert client.patch("/api/leaves/%s/decision" % leave_id, headers=admin_headers,
                        json={"status": "Approved", "admin_comment": "Checked"}).status_code == 200
    assert client.get("/api/leaves", headers=employee_headers).get_json()["leave_requests"][0]["status"] == "Approved"

    admin_headers = auth_header(client, "admin@example.com", "admin-pass")
    # Create a separate Pending request to verify rejection cache refresh.
    second = client.post("/api/leaves", headers=employee_headers, json={
        "leave_type": "Sick", "start_date": "2026-11-10",
        "end_date": "2026-11-11", "reason": "Reject cache test",
    })
    second_id = second.get_json()["leave_request"]["id"]
    assert client.patch("/api/leaves/%s/decision" % second_id, headers=admin_headers,
                        json={"status": "Rejected", "admin_comment": "Not possible"}).status_code == 200
    statuses = [item["status"] for item in client.get("/api/leaves", headers=employee_headers).get_json()["leave_requests"]]
    assert "Rejected" in statuses

    third = client.post("/api/leaves", headers=employee_headers, json={
        "leave_type": "Personal", "start_date": "2026-12-10",
        "end_date": "2026-12-11", "reason": "Delete cache test",
    })
    third_id = third.get_json()["leave_request"]["id"]
    assert client.delete("/api/leaves/%s" % third_id, headers=employee_headers).status_code == 200
    remaining = client.get("/api/leaves", headers=employee_headers).get_json()["leave_requests"]
    assert all(item["id"] != third_id for item in remaining)
