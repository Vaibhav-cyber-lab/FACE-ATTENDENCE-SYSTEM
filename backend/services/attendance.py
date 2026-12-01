from datetime import date, datetime, timedelta
from extensions import db
from models import Attendance


def _close_stale_sessions(now=None):
    """Close open sessions after the configured no-detection grace period."""
    from flask import current_app
    now = now or datetime.now()
    timeout = int(current_app.config.get("ATTENDANCE_ABSENCE_TIMEOUT_SECONDS", 300))
    cutoff = now - timedelta(seconds=timeout)
    stale = Attendance.query.filter(Attendance.check_out.is_(None), Attendance.last_seen.isnot(None), Attendance.last_seen <= cutoff).all()
    for row in stale:
        exit_at = row.last_seen + timedelta(seconds=timeout)
        row.check_out = exit_at
        if row.check_in:
            row.duration_seconds = max(row.duration_seconds, int((exit_at - row.check_in).total_seconds()))
    return len(stale)


def record_attendance(student, source="face", distance=None, session_id=None, now=None, started_at=None):
    """Create or refresh a student's attendance session; multiple sessions/day are allowed."""
    from flask import current_app
    now = now or datetime.now()
    timeout = int(current_app.config.get("ATTENDANCE_ABSENCE_TIMEOUT_SECONDS", 300))
    _close_stale_sessions(now)
    active = (Attendance.query.filter_by(student_id=student.id, attendance_date=now.date(), check_out=None)
              .order_by(Attendance.check_in.desc()).first())
    if active:
        previous_seen = active.last_seen or active.check_in or now
        gap = max(0, int((now - previous_seen).total_seconds()))
        if gap <= timeout:
            active.duration_seconds += gap
            active.last_seen = now
            active.confidence = distance if distance is not None else active.confidence
            db.session.commit()
            return active, False
        # Defensive fallback; _close_stale_sessions normally handled this row.
        active.check_out = previous_seen + timedelta(seconds=timeout)
        active.duration_seconds = max(active.duration_seconds, int((active.check_out - active.check_in).total_seconds()))
    check_in = started_at or now
    row = Attendance(student_id=student.id, session_id=session_id, attendance_date=check_in.date(),
                     check_in=check_in, last_seen=now, duration_seconds=max(0, int((now - check_in).total_seconds())),
                     status="Present", source=source, confidence=distance)
    db.session.add(row)
    db.session.commit()
    return row, True


def close_stale_sessions(now=None):
    count = _close_stale_sessions(now)
    if count:
        db.session.commit()
    return count
