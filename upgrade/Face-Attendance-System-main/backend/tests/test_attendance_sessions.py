from datetime import datetime, timedelta

from extensions import db
from models import Attendance, Student
from services.attendance import record_attendance


def test_student_can_have_multiple_sessions_and_timeout_closes_previous(app):
    with app.app_context():
        student = Student(student_id="SESSION-001", full_name="Test Student")
        db.session.add(student)
        db.session.commit()
        start = datetime(2026, 1, 1, 9, 0, 0)

        first, created = record_attendance(student, now=start)
        assert created is True
        refreshed, created = record_attendance(student, now=start + timedelta(minutes=1))
        assert created is False
        assert refreshed.id == first.id
        assert refreshed.duration_seconds == 60

        second, created = record_attendance(student, now=start + timedelta(minutes=7))
        assert created is True
        assert second.id != first.id
        db.session.refresh(first)
        assert first.check_out == start + timedelta(minutes=6)
        assert first.duration_seconds == 360

        rows = Attendance.query.filter_by(student_id=student.id).all()
        assert len(rows) == 2
