import re
from flask import Blueprint, jsonify, request
from flask_login import login_required
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from extensions import db
from models import Student, ClassRoom, FaceSample
from services.audit import log_action
from utils.security import admin_required, clean_str

students_bp = Blueprint("students", __name__)


def serialize(s):
    return {"id": s.id, "student_uid": s.student_uid, "student_id": s.student_id,
            "roll_number": s.roll_number, "full_name": s.full_name, "email": s.email,
            "phone": s.phone, "department": s.department, "class_id": s.class_id,
            "class_name": s.classroom.name if s.classroom else None,
            "profile_image": s.profile_image, "face_registered": bool(s.face_registered),
            "face_samples": len(s.face_samples), "created_at": s.created_at.isoformat() if s.created_at else None}


def validated(data):
    student_id = clean_str(data.get("student_id"), 50)
    full_name = clean_str(data.get("full_name"), 150)
    email = clean_str(data.get("email"), 120)
    phone = clean_str(data.get("phone"), 20)
    if not student_id or not full_name:
        return None, "Student ID and full name are required"
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return None, "Enter a valid email address"
    if phone and not re.fullmatch(r"[+0-9() .-]{7,20}", phone):
        return None, "Enter a valid phone number"
    class_id = data.get("class_id") or None
    if class_id:
        try:
            class_id = int(class_id)
        except (TypeError, ValueError):
            return None, "Invalid class selection"
        if not db.session.get(ClassRoom, class_id):
            return None, "Selected class does not exist"
    return {"student_id": student_id, "full_name": full_name,
            "roll_number": clean_str(data.get("roll_number"), 50), "email": email,
            "phone": phone, "department": clean_str(data.get("department"), 100),
            "class_id": class_id}, None


@students_bp.get("")
@login_required
def list_students():
    q = clean_str(request.args.get("q"), 100)
    page = max(request.args.get("page", 1, type=int), 1)
    per_page = min(max(request.args.get("per_page", 10, type=int), 1), 100)
    query = Student.query
    if q:
        term = f"%{q}%"
        query = query.filter(or_(Student.student_id.ilike(term), Student.full_name.ilike(term), Student.roll_number.ilike(term), Student.email.ilike(term)))
    pagination = query.order_by(Student.full_name.asc()).paginate(page=page, per_page=per_page, error_out=False)
    return jsonify(success=True, items=[serialize(s) for s in pagination.items], page=page,
                   per_page=per_page, total=pagination.total, pages=pagination.pages)


@students_bp.post("")
@admin_required
def create_student():
    data, error = validated(request.get_json(silent=True) or {})
    if error:
        return jsonify(success=False, message=error), 400
    for key in ("student_id", "roll_number", "email"):
        value = data.get(key)
        if value and Student.query.filter(getattr(Student, key) == value).first():
            return jsonify(success=False, message=f"{key.replace('_', ' ').title()} already exists"), 409
    student = Student(**data)
    db.session.add(student)
    log_action("CREATE_STUDENT", entity="student", details=f"Created student {student.student_id}")
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(success=False, message="Student conflicts with an existing record"), 409
    return jsonify(success=True, message="Student registered", student=serialize(student)), 201


@students_bp.get("/<int:student_id>")
@login_required
def get_student(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        return jsonify(success=False, message="Student not found"), 404
    return jsonify(success=True, student=serialize(student))


@students_bp.put("/<int:student_id>")
@admin_required
def update_student(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        return jsonify(success=False, message="Student not found"), 404
    data, error = validated(request.get_json(silent=True) or {})
    if error:
        return jsonify(success=False, message=error), 400
    for key, value in data.items():
        conflict = Student.query.filter(getattr(Student, key) == value, Student.id != student.id).first() if value and key in ("student_id", "roll_number", "email") else None
        if conflict:
            return jsonify(success=False, message=f"{key.replace('_', ' ').title()} already exists"), 409
        setattr(student, key, value)
    log_action("UPDATE_STUDENT", entity="student", entity_id=student.id)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(success=False, message="Student conflicts with an existing record"), 409
    return jsonify(success=True, message="Student updated", student=serialize(student))


@students_bp.delete("/<int:student_id>")
@admin_required
def delete_student(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        return jsonify(success=False, message="Student not found"), 404
    log_action("DELETE_STUDENT", entity="student", entity_id=student.id, details=student.student_id)
    db.session.delete(student)
    db.session.commit()
    return jsonify(success=True, message="Student deleted")
