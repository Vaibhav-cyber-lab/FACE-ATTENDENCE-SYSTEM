from datetime import datetime
from flask import Blueprint, jsonify, request, session
from flask_login import current_user, login_user, logout_user, login_required
from flask_wtf.csrf import generate_csrf
from extensions import db, limiter
from models import User
from services.audit import log_action

auth_bp = Blueprint("auth", __name__)


@auth_bp.get("/csrf")
def csrf_token():
    return jsonify(success=True, csrfToken=generate_csrf())


@auth_bp.post("/login")
@limiter.limit("8 per minute")
def login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    user = User.query.filter_by(username=username).first()
    if not user or not user.check_password(password):
        return jsonify(success=False, message="Invalid username or password"), 401
    if not user.is_active:
        return jsonify(success=False, message="Your account is disabled"), 403
    csrf_session_token = session.get("csrf_token")
    session.clear()
    if csrf_session_token:
        session["csrf_token"] = csrf_session_token
    login_user(user, remember=False, fresh=True)
    session.permanent = True
    user.last_login = datetime.utcnow()
    log_action("LOGIN", entity="user", entity_id=user.id, details=f"User {user.username} logged in")
    db.session.commit()
    return jsonify(success=True, message="Login successful", user={"id": user.id, "username": user.username, "role": user.role})


@auth_bp.post("/logout")
@login_required
def logout():
    log_action("LOGOUT", entity="user", entity_id=current_user.id)
    db.session.commit()
    logout_user()
    return jsonify(success=True, message="Logged out")


@auth_bp.get("/me")
@login_required
def me():
    return jsonify(success=True, user={"id": current_user.id, "username": current_user.username, "role": current_user.role})


@auth_bp.post("/change-password")
@login_required
def change_password():
    data = request.get_json(silent=True) or {}
    if not current_user.check_password(str(data.get("current_password", ""))):
        return jsonify(success=False, message="Current password is incorrect"), 400
    new_password = str(data.get("new_password", ""))
    if len(new_password) < 10:
        return jsonify(success=False, message="New password must be at least 10 characters"), 400
    current_user.set_password(new_password)
    log_action("CHANGE_PASSWORD", entity="user", entity_id=current_user.id)
    db.session.commit()
    return jsonify(success=True, message="Password changed")
