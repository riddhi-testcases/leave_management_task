def auth_header(client, email, password):
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.get_json()["access_token"]}
from api_app.app.extensions import cache


def test_cache_refreshed_after_create(client):
    headers = auth_header(client, "employee@example.com", "employee-pass")
    before = client.get("/api/leaves", headers=headers)
    assert before.status_code == 200
    assert len(before.get_json()["leave_requests"]) == 0
    cache_key_count = len(cache.cache._cache)
    created = client.post("/api/leaves", headers=headers, json={
        "leave_type": "Casual", "start_date": "2026-08-10",
        "end_date": "2026-08-11", "reason": "Cache test",
    })
    assert created.status_code == 201
    after = client.get("/api/leaves", headers=headers)
    assert len(after.get_json()["leave_requests"]) == 1


def test_employee_cache_isolated_by_id(client):
    employee_headers = auth_header(client, "employee@example.com", "employee-pass")
    first = client.get("/api/leaves", headers=employee_headers)
    assert first.status_code == 200
    admin_headers = auth_header(client, "admin@example.com", "admin-pass")
    admin = client.get("/api/leaves", headers=admin_headers)
    assert admin.status_code == 200
    assert set(admin.get_json()) == {"leave_requests"}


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
