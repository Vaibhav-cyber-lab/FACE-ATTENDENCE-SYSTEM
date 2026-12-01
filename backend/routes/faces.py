from flask import Blueprint, jsonify, request
from flask_login import login_required
from extensions import db
from models import Student, FaceSample, RecognitionState
from services.face_engine import save_sample, train_model, model_status, recognize
from services.attendance import record_attendance, close_stale_sessions
from services.audit import log_action
from utils.security import admin_required

faces_bp = Blueprint("faces", __name__)


@faces_bp.post("/students/<int:student_id>/samples")
@admin_required
def add_sample(student_id):
    student = db.session.get(Student, student_id)
    if not student:
        return jsonify(success=False, message="Student not found"), 404
    try:
        count = save_sample(student, (request.get_json(silent=True) or {}).get("image"))
    except (ValueError, RuntimeError) as exc:
        db.session.rollback()
        return jsonify(success=False, message=str(exc)), 400
    log_action("FACE_SAMPLE_ADDED", entity="student", entity_id=student.id, details=f"Samples: {count}")
    db.session.commit()
    return jsonify(success=True, message="Face sample saved", samples=count,
                   required=current_required(), face_registered=student.face_registered), 201


def current_required():
    from flask import current_app
    return current_app.config["FACE_REQUIRED_SAMPLES"]


@faces_bp.post("/train")
@admin_required
def train():
    try:
        result = train_model()
    except RuntimeError as exc:
        return jsonify(success=False, message=str(exc)), 400
    log_action("FACE_MODEL_TRAINED", entity="face_model", details=str(result))
    db.session.commit()
    return jsonify(success=True, message="Recognition model trained", training=result)


@faces_bp.get("/model-status")
@login_required
def status():
    return jsonify(success=True, model=model_status(), required_samples=current_required())


@faces_bp.post("/recognize")
@login_required
def recognize_face():
    from datetime import datetime
    from flask import current_app
    close_stale_sessions()
    try:
        student, distance, threshold = recognize((request.get_json(silent=True) or {}).get("image"))
    except (ValueError, RuntimeError) as exc:
        # A no-face/ambiguous frame breaks the consecutive-match streak.
        RecognitionState.query.delete()
        db.session.commit()
        return jsonify(success=False, message=str(exc)), 400
    now = datetime.now()
    if not student:
        RecognitionState.query.delete()
        db.session.commit()
        return jsonify(success=True, matched=False, message="Unknown face", lbph_distance=distance, threshold=threshold)

    # Require consecutive, time-bounded matches of the same student before check-in.
    RecognitionState.query.filter(RecognitionState.student_id != student.id).delete(synchronize_session=False)
    state = db.session.get(RecognitionState, student.id)
    window = int(current_app.config.get("FACE_CONFIRMATION_WINDOW_SECONDS", 15))
    if not state:
        state = RecognitionState(student_id=student.id, consecutive_count=0, first_match_at=now)
        db.session.add(state)
    if state.last_match_at and (now - state.last_match_at).total_seconds() > window:
        state.consecutive_count = 0
        state.first_match_at = now
    state.consecutive_count = min(state.consecutive_count + 1, int(current_app.config.get("FACE_CONFIRMATION_FRAMES", 5)))
    state.last_match_at = now
    required = int(current_app.config.get("FACE_CONFIRMATION_FRAMES", 5))
    confirmed = state.consecutive_count >= required
    db.session.commit()
    attendance = None
    created = False
    if confirmed:
        row, created = record_attendance(student, source="face", distance=distance, now=now, started_at=state.first_match_at)
        attendance = {"id": row.id, "status": row.status, "created": created,
                      "check_in": row.check_in.isoformat() if row.check_in else None,
                      "check_out": row.check_out.isoformat() if row.check_out else None,
                      "duration_seconds": row.duration_seconds, "is_open": row.check_out is None}
    return jsonify(success=True, matched=True, confirmed=confirmed,
                   consecutive_matches=state.consecutive_count, required_matches=required,
                   student={"id": student.id, "student_id": student.student_id, "full_name": student.full_name},
                   attendance=attendance, lbph_distance=distance, threshold=threshold)
