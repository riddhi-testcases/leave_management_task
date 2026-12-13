def auth_header(client, email, password):
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.get_json()["access_token"]}
from api_app.app.extensions import db
from api_app.app.models import Employee, LeaveRequest
import datetime
from datetime import timedelta
from flask_jwt_extended import create_access_token


def test_employee_sees_only_own_requests(app, client):
    headers = auth_header(client, "employee@example.com", "employee-pass")
    response = client.get("/api/leaves", headers=headers)
    assert response.status_code == 200
    assert all(item["employee_id"] == 1 for item in response.get_json()["leave_requests"])


def test_employee_cannot_access_another_request(app, client):
    with app.app_context():
        second = Employee(full_name="Second", email="second@example.com", role="Employee")
        second.set_password("password")
        db.session.add(second)
        db.session.flush()
        leave = LeaveRequest(employee_id=second.id, leave_type="Sick",
            start_date=datetime.date(2026, 4, 1), end_date=datetime.date(2026, 4, 2),
            reason="Test", status="Pending")
        db.session.add(leave)
        db.session.commit()
        leave_id = leave.id
    headers = auth_header(client, "employee@example.com", "employee-pass")
    response = client.get("/api/leaves/%s" % leave_id, headers=headers)
    assert response.status_code == 403


def test_employee_cannot_decide_request(client, app):
    employee_headers = auth_header(client, "employee@example.com", "employee-pass")
    created = client.post("/api/leaves", headers=employee_headers, json={
        "leave_type": "Casual", "start_date": "2026-05-10",
        "end_date": "2026-05-11", "reason": "Test",
    })
    leave_id = created.get_json()["leave_request"]["id"]
    response = client.patch("/api/leaves/%s/decision" % leave_id, headers=employee_headers,
                            json={"status": "Approved"})
    assert response.status_code == 403


def test_admin_can_approve_pending_request(client):
    employee_headers = auth_header(client, "employee@example.com", "employee-pass")
    created = client.post("/api/leaves", headers=employee_headers, json={
        "leave_type": "Casual", "start_date": "2026-06-10",
        "end_date": "2026-06-11", "reason": "Test",
    })
    leave_id = created.get_json()["leave_request"]["id"]
    admin_headers = auth_header(client, "admin@example.com", "admin-pass")
    response = client.patch("/api/leaves/%s/decision" % leave_id, headers=admin_headers,
                            json={"status": "Approved", "admin_comment": "Approved for event"})
    assert response.status_code == 200
    assert response.get_json()["leave_request"]["status"] == "Approved"


def test_employee_crafted_status_and_comment_are_ignored(client, app):
    headers = auth_header(client, "employee@example.com", "employee-pass")
    created = client.post("/api/leaves", headers=headers, json={
        "leave_type": "Casual", "start_date": "2026-07-10",
        "end_date": "2026-07-11", "reason": "Test",
    })
    leave_id = created.get_json()["leave_request"]["id"]
    response = client.patch("/api/leaves/%s" % leave_id, headers=headers, json={
        "reason": "Changed reason", "status": "Approved", "admin_comment": "Forged",
    })
    assert response.status_code == 200
    with app.app_context():
        leave = db.session.get(LeaveRequest, leave_id)
        assert leave.status == "Pending"
        assert leave.admin_comment is None
        assert leave.reason == "Changed reason"


def test_no_invalid_and_expired_tokens_are_rejected(app, client):
    assert client.get("/api/leaves").status_code == 401
    assert client.get("/api/leaves", headers={"Authorization": "Bearer invalid-token"}).status_code == 401
    with app.app_context():
        expired = create_access_token(
            identity="1",
            additional_claims={"role": "Employee"},
            expires_delta=timedelta(seconds=-1),
        )
    response = client.get("/api/leaves", headers={"Authorization": "Bearer " + expired})
    assert response.status_code == 401


def test_update_and_delete_database_state(client, app):
    headers = auth_header(client, "employee@example.com", "employee-pass")
    created = client.post("/api/leaves", headers=headers, json={
        "leave_type": "Sick", "start_date": "2026-09-10",
        "end_date": "2026-09-11", "reason": "Original",
    })
    leave_id = created.get_json()["leave_request"]["id"]
    updated = client.patch("/api/leaves/%s" % leave_id, headers=headers, json={
        "leave_type": "Personal", "reason": "Updated",
    })
    assert updated.status_code == 200
    with app.app_context():
        leave = db.session.get(LeaveRequest, leave_id)
        assert leave.leave_type == "Personal"
        assert leave.reason == "Updated"
    deleted = client.delete("/api/leaves/%s" % leave_id, headers=headers)
    assert deleted.status_code == 200
    with app.app_context():
        assert db.session.get(LeaveRequest, leave_id) is None


def test_admin_cannot_edit_pending_request_and_redecision_is_rejected(client, app):
    employee_headers = auth_header(client, "employee@example.com", "employee-pass")
    created = client.post("/api/leaves", headers=employee_headers, json={
        "leave_type": "Casual", "start_date": "2026-10-10",
        "end_date": "2026-10-11", "reason": "Pending",
    })
    leave_id = created.get_json()["leave_request"]["id"]
    admin_headers = auth_header(client, "admin@example.com", "admin-pass")

    denied_update = client.patch("/api/leaves/%s" % leave_id, headers=admin_headers, json={
        "reason": "Admin should not edit",
    })
    assert denied_update.status_code == 403

    approved = client.patch("/api/leaves/%s/decision" % leave_id, headers=admin_headers, json={
        "status": "Approved",
    })
    assert approved.status_code == 200
    repeated = client.patch("/api/leaves/%s/decision" % leave_id, headers=admin_headers, json={
        "status": "Rejected",
    })
    assert repeated.status_code == 400
    with app.app_context():
        leave = db.session.get(LeaveRequest, leave_id)
        assert leave.status == "Approved"


def test_put_update_method_is_not_advertised(client):
    headers = auth_header(client, "employee@example.com", "employee-pass")
    response = client.put("/api/leaves/999", headers=headers, json={"reason": "No change"})
    assert response.status_code == 405


def test_admin_rejects_invalid_decision_status(app, client):
    employee_headers = auth_header(client, "employee@example.com", "employee-pass")
    created = client.post("/api/leaves", headers=employee_headers, json={
        "leave_type": "Casual", "start_date": "2026-10-20",
        "end_date": "2026-10-21", "reason": "Status test",
    })
    leave_id = created.get_json()["leave_request"]["id"]
    admin_headers = auth_header(client, "admin@example.com", "admin-pass")
    response = client.patch("/api/leaves/%s/decision" % leave_id, headers=admin_headers, json={
        "status": "Pending",
    })
    assert response.status_code == 400
    with app.app_context():
        leave = db.session.get(LeaveRequest, leave_id)
        assert leave.status == "Pending"


def test_admin_comment_must_be_text_and_rejection_does_not_change_request(app, client):
    employee_headers = auth_header(client, "employee@example.com", "employee-pass")
    created = client.post("/api/leaves", headers=employee_headers, json={
        "leave_type": "Casual",
        "start_date": "2026-10-25",
        "end_date": "2026-10-26",
        "reason": "Comment validation",
    })
    leave_id = created.get_json()["leave_request"]["id"]
    admin_headers = auth_header(client, "admin@example.com", "admin-pass")
    response = client.patch(
        "/api/leaves/%s/decision" % leave_id,
        headers=admin_headers,
        json={"status": "Approved", "admin_comment": {"unexpected": "object"}},
    )
    assert response.status_code == 400
    with app.app_context():
        leave = db.session.get(LeaveRequest, leave_id)
        assert leave.status == "Pending"
        assert leave.admin_comment is None
