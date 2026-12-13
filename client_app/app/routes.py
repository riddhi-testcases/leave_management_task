import requests
from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for, current_app
from flask_wtf.csrf import generate_csrf

client_bp = Blueprint("client", __name__)


def api_request(method, path, json=None):
    token = session.get("access_token")
    headers = {"Authorization": "Bearer " + token} if token else {}
    try:
        response = requests.request(
            method,
            current_app.config["API_BASE_URL"] + path,
            json=json,
            headers=headers,
            timeout=10,
        )
        payload = response.json() if response.content else {}
        if response.status_code in (401, 403) and not path.startswith("/api/auth"):
            if response.status_code == 401:
                session.clear()
        return payload, response.status_code
    except requests.RequestException:
        current_app.logger.error("event=API_ERROR actor_id=%s path=%s", session.get("user", {}).get("id"), path)
        return {"error": "The API service is unavailable"}, 502


def login_required(role=None):
    if not session.get("access_token") or not session.get("user"):
        return False
    if role and session["user"].get("role") != role:
        return False
    return True


@client_bp.get("/")
def index():
    if login_required():
        role = session["user"]["role"]
        return redirect(url_for("client.admin_dashboard" if role == "Admin" else "client.employee_dashboard"))
    return redirect(url_for("client.login"))


@client_bp.get("/login")
def login():
    if login_required():
        return redirect(url_for("client.index"))
    return render_template("login.html")


@client_bp.post("/client/login")
def client_login():
    data = request.get_json(silent=True) or {}
    payload, status = api_request("POST", "/api/auth/login", data)
    if status != 200:
        current_app.logger.warning("event=CLIENT_LOGIN_FAILURE")
        return jsonify(payload), status
    session.clear()
    session["access_token"] = payload["access_token"]
    session["user"] = payload["user"]
    current_app.logger.info("event=CLIENT_LOGIN_SUCCESS actor_id=%s", payload["user"]["id"])
    role = payload["user"]["role"]
    destination = "/admin/dashboard" if role == "Admin" else "/employee/dashboard"
    return jsonify({"redirect": destination}), 200


@client_bp.post("/logout")
def logout():
    actor_id = session.get("user", {}).get("id")
    session.clear()
    current_app.logger.info("event=LOGOUT actor_id=%s", actor_id)
    return jsonify({"redirect": "/login"}), 200


@client_bp.get("/employee/dashboard")
def employee_dashboard():
    if not login_required("Employee"):
        return redirect(url_for("client.login"))
    return render_template("employee_dashboard.html")


@client_bp.get("/admin/dashboard")
def admin_dashboard():
    if not login_required("Admin"):
        return redirect(url_for("client.login"))
    return render_template("admin_dashboard.html")


@client_bp.get("/leave/new")
def leave_form():
    if not login_required("Employee"):
        return redirect(url_for("client.login"))
    return render_template("leave_form.html")


@client_bp.get("/client/leaves")
def leaves_proxy():
    if not login_required():
        return jsonify({"error": "Login required"}), 401
    args = request.query_string.decode("utf-8")
    path = "/api/leaves" + ("?" + args if args else "")
    payload, status = api_request("GET", path)
    return jsonify(payload), status


@client_bp.post("/client/leaves")
def create_leave_proxy():
    if not login_required("Employee"):
        return jsonify({"error": "Employee login required"}), 403
    payload, status = api_request("POST", "/api/leaves", request.get_json(silent=True) or {})
    return jsonify(payload), status


@client_bp.route("/client/leaves/<int:leave_id>", methods=["PATCH", "DELETE"])
def leave_detail_proxy(leave_id):
    if not login_required():
        return jsonify({"error": "Login required"}), 401
    payload, status = api_request(
        request.method,
        "/api/leaves/%s" % leave_id,
        request.get_json(silent=True) if request.method != "DELETE" else None,
    )
    return jsonify(payload), status


@client_bp.patch("/client/leaves/<int:leave_id>/decision")
def decision_proxy(leave_id):
    if not login_required("Admin"):
        return jsonify({"error": "Administrator login required"}), 403
    payload, status = api_request(
        "PATCH",
        "/api/leaves/%s/decision" % leave_id,
        request.get_json(silent=True) or {},
    )
    return jsonify(payload), status
