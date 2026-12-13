from datetime import date
from flask import Blueprint, jsonify, request, current_app
from flask_jwt_extended import jwt_required, get_jwt, get_jwt_identity
from ..extensions import db, cache
from ..models import Employee, LeaveRequest

leaves_bp = Blueprint("leaves", __name__, url_prefix="/api/leaves")
VALID_STATUSES = {"Pending", "Approved", "Rejected"}


def parse_date(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("%s is required" % field)
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError("%s must be a valid YYYY-MM-DD date" % field)


def validate_leave(data, require_all=True):
    if not isinstance(data, dict):
        raise ValueError("JSON object required")
    fields = ("leave_type", "start_date", "end_date", "reason")
    if require_all:
        missing = [field for field in fields if not isinstance(data.get(field), str) or not data.get(field).strip()]
        if missing:
            raise ValueError("Missing required fields: " + ", ".join(missing))
    if "leave_type" in data and (not isinstance(data["leave_type"], str) or not data["leave_type"].strip()):
        raise ValueError("leave_type is required")
    if "reason" in data and (not isinstance(data["reason"], str) or not data["reason"].strip()):
        raise ValueError("reason is required")
    start = parse_date(data["start_date"], "start_date") if "start_date" in data else None
    end = parse_date(data["end_date"], "end_date") if "end_date" in data else None
    if start and end and end < start:
        raise ValueError("end_date cannot precede start_date")
    return start, end


def invalidate_leave_cache():
    cache.clear()


@leaves_bp.get("")
@jwt_required()
def list_leaves():
    employee_id = int(get_jwt_identity())
    claims = get_jwt()
    role = claims.get("role")
    status = request.args.get("status")
    employee_filter = request.args.get("employee_id", type=int)
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    if status and status not in VALID_STATUSES:
        return jsonify({"error": "Invalid status filter"}), 400
    if role == "Employee" and employee_filter not in (None, employee_id):
        current_app.logger.warning("event=OWNERSHIP_VIOLATION actor_id=%s action=list employee_id=%s", employee_id, employee_filter)
        return jsonify({"error": "Cannot access another employee's requests"}), 403

    try:
        from_dt = date.fromisoformat(date_from) if date_from else None
        to_dt = date.fromisoformat(date_to) if date_to else None
    except ValueError:
        return jsonify({"error": "Invalid date range"}), 400
    if date_from and date_to and to_dt < from_dt:
        return jsonify({"error": "Invalid date range"}), 400

    cache_key = "leaves:%s:%s:%s:%s:%s:%s" % (
        role, employee_id, status or "", employee_filter or "", date_from or "", date_to or ""
    )
    cached = cache.get(cache_key)
    if cached is not None:
        current_app.logger.info("event=CACHE_HIT key=%s actor_id=%s", cache_key, employee_id)
        return jsonify(cached)

    query = LeaveRequest.query
    if role == "Employee":
        query = query.filter(LeaveRequest.employee_id == employee_id)
    elif role != "Admin":
        return jsonify({"error": "Unauthorized role"}), 403
    if status:
        query = query.filter(LeaveRequest.status == status)
    if role == "Admin" and employee_filter:
        query = query.filter(LeaveRequest.employee_id == employee_filter)
    if date_from:
        query = query.filter(LeaveRequest.start_date >= from_dt)
    if date_to:
        query = query.filter(LeaveRequest.start_date <= to_dt)

    items = [item.to_dict() for item in query.order_by(LeaveRequest.created_at.desc()).all()]
    response = {"leave_requests": items}
    cache.set(cache_key, response)
    current_app.logger.info("event=CACHE_MISS key=%s actor_id=%s", cache_key, employee_id)
    return jsonify(response)


@leaves_bp.post("")
@jwt_required()
def create_leave():
    employee_id = int(get_jwt_identity())
    role = get_jwt().get("role")
    if role != "Employee":
        current_app.logger.warning("event=AUTHORIZATION_DENIED actor_id=%s action=create_leave", employee_id)
        return jsonify({"error": "Only employees can create leave requests"}), 403
    data = request.get_json(silent=True)
    try:
        start, end = validate_leave(data)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    leave = LeaveRequest(
        employee_id=employee_id,
        leave_type=data["leave_type"].strip(),
        start_date=start,
        end_date=end,
        reason=data["reason"].strip(),
        status="Pending",
    )
    db.session.add(leave)
    db.session.commit()
    invalidate_leave_cache()
    current_app.logger.info("event=LEAVE_CREATED actor_id=%s request_id=%s", employee_id, leave.id)
    return jsonify({"message": "Leave request created", "leave_request": leave.to_dict()}), 201


@leaves_bp.get("/<int:leave_id>")
@jwt_required()
def get_leave(leave_id):
    employee_id = int(get_jwt_identity())
    role = get_jwt().get("role")
    leave = db.session.get(LeaveRequest, leave_id)
    if not leave:
        return jsonify({"error": "Leave request not found"}), 404
    if role != "Admin" and leave.employee_id != employee_id:
        current_app.logger.warning("event=OWNERSHIP_VIOLATION actor_id=%s request_id=%s", employee_id, leave_id)
        return jsonify({"error": "Cannot access another employee's request"}), 403
    return jsonify({"leave_request": leave.to_dict()}), 200


def update_leave(leave_id):
    employee_id = int(get_jwt_identity())
    role = get_jwt().get("role")
    if role != "Employee":
        current_app.logger.warning(
            "event=AUTHORIZATION_DENIED actor_id=%s action=update_leave request_id=%s",
            employee_id,
            leave_id,
        )
        return jsonify({"error": "Only the employee who owns the request can update it"}), 403
    leave = db.session.get(LeaveRequest, leave_id)
    if not leave:
        return jsonify({"error": "Leave request not found"}), 404
    if role == "Employee" and leave.employee_id != employee_id:
        current_app.logger.warning("event=OWNERSHIP_VIOLATION actor_id=%s request_id=%s", employee_id, leave_id)
        return jsonify({"error": "Cannot update another employee's request"}), 403
    if role != "Employee":
        return jsonify({"error": "Unauthorized role"}), 403
    if leave.status != "Pending":
        return jsonify({"error": "Only pending requests can be updated"}), 400
    data = request.get_json(silent=True)
    try:
        start, end = validate_leave(data, require_all=False)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    if "leave_type" in data:
        leave.leave_type = data["leave_type"].strip()
    if "start_date" in data:
        leave.start_date = start
    if "end_date" in data:
        leave.end_date = end
    if "reason" in data:
        leave.reason = data["reason"].strip()
    if leave.end_date < leave.start_date:
        db.session.rollback()
        return jsonify({"error": "end_date cannot precede start_date"}), 400
    db.session.commit()
    invalidate_leave_cache()
    current_app.logger.info("event=LEAVE_UPDATED actor_id=%s request_id=%s", employee_id, leave.id)
    return jsonify({"message": "Leave request updated", "leave_request": leave.to_dict()}), 200


@leaves_bp.patch("/<int:leave_id>")
@jwt_required()
def patch_leave(leave_id):
    return update_leave(leave_id)


@leaves_bp.delete("/<int:leave_id>")
@jwt_required()
def delete_leave(leave_id):
    employee_id = int(get_jwt_identity())
    leave = db.session.get(LeaveRequest, leave_id)
    if not leave:
        return jsonify({"error": "Leave request not found"}), 404
    if get_jwt().get("role") != "Employee" or leave.employee_id != employee_id:
        current_app.logger.warning("event=OWNERSHIP_VIOLATION actor_id=%s request_id=%s", employee_id, leave_id)
        return jsonify({"error": "Only the owner can cancel a request"}), 403
    if leave.status != "Pending":
        return jsonify({"error": "Only pending requests can be cancelled"}), 400
    request_id = leave.id
    db.session.delete(leave)
    db.session.commit()
    invalidate_leave_cache()
    current_app.logger.info("event=LEAVE_CANCELLED actor_id=%s request_id=%s", employee_id, request_id)
    return jsonify({"message": "Leave request cancelled"}), 200


@leaves_bp.patch("/<int:leave_id>/decision")
@jwt_required()
def decide_leave(leave_id):
    actor_id = int(get_jwt_identity())
    if get_jwt().get("role") != "Admin":
        current_app.logger.warning("event=AUTHORIZATION_DENIED actor_id=%s action=decision request_id=%s", actor_id, leave_id)
        return jsonify({"error": "Administrator access required"}), 403
    leave = db.session.get(LeaveRequest, leave_id)
    if not leave:
        return jsonify({"error": "Leave request not found"}), 404
    if leave.status != "Pending":
        return jsonify({"error": "This request has already been decided"}), 400
    data = request.get_json(silent=True) or {}
    status = data.get("status")
    if status not in {"Approved", "Rejected"}:
        return jsonify({"error": "Status must be Approved or Rejected"}), 400
    leave.status = status
    leave.admin_comment = (data.get("admin_comment") or "").strip() or None
    db.session.commit()
    invalidate_leave_cache()
    event = "LEAVE_APPROVED" if status == "Approved" else "LEAVE_REJECTED"
    current_app.logger.info("event=%s actor_id=%s request_id=%s", event, actor_id, leave.id)
    return jsonify({"message": "Leave request " + status.lower(), "leave_request": leave.to_dict()}), 200
