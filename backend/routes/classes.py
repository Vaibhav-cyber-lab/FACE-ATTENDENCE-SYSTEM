from flask import Blueprint, jsonify, request
from flask_login import login_required
from extensions import db
from models import ClassRoom
from utils.security import admin_required, clean_str

classes_bp = Blueprint("classes", __name__)


@classes_bp.get("")
@login_required
def list_classes():
    rows = ClassRoom.query.order_by(ClassRoom.name).all()
    return jsonify(success=True, items=[{"id": c.id, "name": c.name, "department": c.department, "section": c.section, "student_count": len(c.students)} for c in rows])


@classes_bp.post("")
@admin_required
def create_class():
    data = request.get_json(silent=True) or {}
    name = clean_str(data.get("name"), 100)
    if not name:
        return jsonify(success=False, message="Class name is required"), 400
    if ClassRoom.query.filter_by(name=name).first():
        return jsonify(success=False, message="Class already exists"), 409
    row = ClassRoom(name=name, department=clean_str(data.get("department"), 100), section=clean_str(data.get("section"), 50))
    db.session.add(row)
    db.session.commit()
    return jsonify(success=True, item={"id": row.id, "name": row.name}), 201


@classes_bp.delete("/<int:class_id>")
@admin_required
def delete_class(class_id):
    row = db.session.get(ClassRoom, class_id)
    if not row:
        return jsonify(success=False, message="Class not found"), 404
    if row.students:
        return jsonify(success=False, message="Move or remove students from this class first"), 409
    db.session.delete(row)
    db.session.commit()
    return jsonify(success=True, message="Class deleted")
