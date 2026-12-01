import csv
import io
from datetime import date
from flask import Blueprint, jsonify, request, Response
from flask_login import login_required
from models import Attendance
from services.attendance import close_stale_sessions

reports_bp = Blueprint("reports", __name__)


@reports_bp.get("/daily")
@login_required
def daily():
    close_stale_sessions()
    day_str = request.args.get("date", date.today().isoformat())
    try:
        day = date.fromisoformat(day_str)
    except ValueError:
        return jsonify(success=False, message="Date must be YYYY-MM-DD"), 400
    rows = Attendance.query.filter_by(attendance_date=day).all()
    return jsonify(success=True, date=day.isoformat(), total=len(rows),
                   present=sum(1 for r in rows if r.status.lower() == "present"),
                   items=[{"student_id": r.student.student_id, "full_name": r.student.full_name,
                           "class": r.student.classroom.name if r.student.classroom else "",
                           "check_in": r.check_in.isoformat() if r.check_in else "",
                           "check_out": r.check_out.isoformat() if r.check_out else "",
                           "duration_seconds": r.duration_seconds, "status": r.status} for r in rows])


@reports_bp.get("/export")
@login_required
def export_csv():
    close_stale_sessions()
    start = request.args.get("start", date.today().isoformat())
    end = request.args.get("end", start)
    try:
        start_date, end_date = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError:
        return jsonify(success=False, message="Dates must be YYYY-MM-DD"), 400
    if end_date < start_date or (end_date - start_date).days > 366:
        return jsonify(success=False, message="Invalid date range (maximum 366 days)"), 400
    rows = Attendance.query.filter(Attendance.attendance_date >= start_date, Attendance.attendance_date <= end_date).order_by(Attendance.attendance_date).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Student ID", "Name", "Class", "Date", "Entry time", "Exit time", "Session duration seconds", "Session duration minutes", "Daily total duration seconds", "Daily total duration minutes", "Status", "Source"])
    daily_totals = {}
    for r in rows:
        key = (r.student_id, r.attendance_date)
        daily_totals[key] = daily_totals.get(key, 0) + (r.duration_seconds or 0)
    for r in rows:
        total_seconds = daily_totals[(r.student_id, r.attendance_date)]
        writer.writerow([r.student.student_id, r.student.full_name, r.student.classroom.name if r.student.classroom else "", r.attendance_date.isoformat(), r.check_in.isoformat() if r.check_in else "", r.check_out.isoformat() if r.check_out else "", r.duration_seconds, round((r.duration_seconds or 0) / 60, 2), total_seconds, round(total_seconds / 60, 2), r.status, r.source])
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": f"attachment; filename=attendance-{start}-{end}.csv"})
