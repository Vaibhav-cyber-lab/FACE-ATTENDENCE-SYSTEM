from datetime import datetime, date
import uuid
from flask_login import UserMixin
from extensions import db


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="admin")
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    last_login = db.Column(db.DateTime)

    @property
    def is_active(self):
        return bool(self.active)

    def set_password(self, password):
        from werkzeug.security import generate_password_hash
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        from werkzeug.security import check_password_hash
        return check_password_hash(self.password_hash or "", password)


class ClassRoom(db.Model):
    __tablename__ = "classes"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    department = db.Column(db.String(100))
    section = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    students = db.relationship("Student", back_populates="classroom", lazy=True)


class Student(db.Model):
    __tablename__ = "students"
    id = db.Column(db.Integer, primary_key=True)
    student_uid = db.Column(db.String(36), unique=True, default=lambda: str(uuid.uuid4()), nullable=False)
    student_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    roll_number = db.Column(db.String(50), unique=True)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(120), unique=True)
    phone = db.Column(db.String(20))
    department = db.Column(db.String(100))
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"))
    profile_image = db.Column(db.String(255))
    face_registered = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    classroom = db.relationship("ClassRoom", back_populates="students")
    attendance_records = db.relationship("Attendance", back_populates="student", cascade="all, delete-orphan")
    face_samples = db.relationship("FaceSample", back_populates="student", cascade="all, delete-orphan")


class AttendanceSession(db.Model):
    __tablename__ = "attendance_sessions"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id"))
    start_time = db.Column(db.DateTime)
    end_time = db.Column(db.DateTime)
    active = db.Column(db.Boolean, default=False, nullable=False)
    classroom = db.relationship("ClassRoom")
    attendance_records = db.relationship("Attendance", back_populates="session")


class Attendance(db.Model):
    __tablename__ = "attendance"
    __table_args__ = (db.Index("ix_attendance_student_date", "student_id", "attendance_date"),)
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    session_id = db.Column(db.Integer, db.ForeignKey("attendance_sessions.id"))
    attendance_date = db.Column(db.Date, nullable=False, default=date.today)
    check_in = db.Column(db.DateTime)
    check_out = db.Column(db.DateTime)
    last_seen = db.Column(db.DateTime)
    duration_seconds = db.Column(db.Integer, default=0, nullable=False)
    status = db.Column(db.String(20), default="Present", nullable=False)
    confidence = db.Column(db.Float)
    source = db.Column(db.String(30), default="face", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    student = db.relationship("Student", back_populates="attendance_records")
    session = db.relationship("AttendanceSession", back_populates="attendance_records")


class FaceSample(db.Model):
    __tablename__ = "face_samples"
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False, index=True)
    file_path = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    student = db.relationship("Student", back_populates="face_samples")


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    action = db.Column(db.String(100), nullable=False)
    entity = db.Column(db.String(100))
    entity_id = db.Column(db.String(100))
    details = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    user = db.relationship("User")


class AppSetting(db.Model):
    __tablename__ = "settings"
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False)
    value = db.Column(db.Text)


class RecognitionState(db.Model):
    __tablename__ = "recognition_states"
    student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), primary_key=True)
    consecutive_count = db.Column(db.Integer, nullable=False, default=0)
    first_match_at = db.Column(db.DateTime)
    last_match_at = db.Column(db.DateTime)
