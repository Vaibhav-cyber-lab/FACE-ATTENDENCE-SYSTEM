from datetime import date, datetime
from flask import Blueprint, jsonify, request
from flask_login import login_required
from sqlalchemy import func
from extensions import db
from models import Attendance, Student
from services.audit import log_action
from utils.security import admin_required
from services.attendance import close_stale_sessions, record_attendance

attendance_bp = Blueprint("attendance", __name__)


def row_json(r):
    return {"id": r.id, "student_id": r.student.student_id, "student_name": r.student.full_name,
            "class_name": r.student.classroom.name if r.student.classroom else None,
            "date": r.attendance_date.isoformat(), "check_in": r.check_in.isoformat() if r.check_in else None,
            "check_out": r.check_out.isoformat() if r.check_out else None, "status": r.status,
            "source": r.source, "lbph_distance": r.confidence,
            "exit_time": r.check_out.isoformat() if r.check_out else None,
            "last_seen": r.last_seen.isoformat() if r.last_seen else None,
            "duration_seconds": r.duration_seconds,
            "daily_total_duration_seconds": db.session.query(func.coalesce(func.sum(Attendance.duration_seconds), 0)).filter(Attendance.student_id == r.student_id, Attendance.attendance_date == r.attendance_date).scalar(),
            "is_open": r.check_out is None}


@attendance_bp.get("")
@login_required
def list_attendance():
    day = request.args.get("date")
    try:
        target = date.fromisoformat(day) if day else date.today()
    except ValueError:
        return jsonify(success=False, message="Date must be YYYY-MM-DD"), 400
    close_stale_sessions()
    rows = Attendance.query.filter_by(attendance_date=target).join(Student).order_by(Attendance.check_in.desc()).all()
    return jsonify(success=True, date=target.isoformat(), items=[row_json(r) for r in rows], total=len(rows))


@attendance_bp.get("/today")
@login_required
def today():
    return list_attendance()


@attendance_bp.post("/manual")
@admin_required
def manual():
    data = request.get_json(silent=True) or {}
    student = db.session.get(Student, data.get("student_id"))
    if not student:
        return jsonify(success=False, message="Student not found"), 404
    status = str(data.get("status", "Present")).title()
    if status not in {"Present", "Late", "Excused"}:
        return jsonify(success=False, message="Status must be Present, Late, or Excused"), 400
    row, created = record_attendance(student, source="manual")
    if not created:
        return jsonify(success=False, message="Student already has an open attendance session"), 409
    row.status = status
    log_action("MANUAL_ATTENDANCE", entity="attendance", details=f"Student {student.student_id}")
    db.session.commit()
    return jsonify(success=True, item=row_json(row)), 201


@attendance_bp.post("/close-stale")
@admin_required
def close_stale():
    count = close_stale_sessions()
    return jsonify(success=True, closed_sessions=count)


@attendance_bp.get("/student/<int:student_id>")
@login_required
def student_attendance(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        return jsonify(success=False, message="Student not found"), 404
    rows = Attendance.query.filter_by(student_id=student.id).order_by(Attendance.attendance_date.desc()).limit(365).all()
    return jsonify(success=True, items=[row_json(r) for r in rows])
