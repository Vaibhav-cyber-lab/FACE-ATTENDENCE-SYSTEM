from datetime import date, timedelta
from flask import Blueprint, jsonify
from flask_login import login_required
from sqlalchemy import func
from models import Student, Attendance
from extensions import db

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("/stats")
@dashboard_bp.get("")
@login_required
def stats():
    today = date.today()
    total = Student.query.count()
    present = db.session.query(func.count(func.distinct(Attendance.student_id))).filter(Attendance.attendance_date == today).scalar() or 0
    recent = Attendance.query.order_by(Attendance.created_at.desc()).limit(8).all()
    weekly = []
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        weekly.append({"date": d.isoformat(), "present": db.session.query(func.count(func.distinct(Attendance.student_id))).filter(Attendance.attendance_date == d).scalar() or 0})
    return jsonify(success=True, stats={"total_students": total, "present_today": present,
                   "absent_today": max(total-present, 0), "attendance_rate": round(present/total*100, 1) if total else 0,
                   "face_registered": Student.query.filter_by(face_registered=True).count()},
                   weekly=weekly, recent=[{"student_name": r.student.full_name, "student_id": r.student.student_id,
                   "status": r.status, "time": r.check_in.isoformat() if r.check_in else None} for r in recent])
