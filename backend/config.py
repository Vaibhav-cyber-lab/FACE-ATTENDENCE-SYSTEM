import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-this-secret")
    ENVIRONMENT = os.getenv("FLASK_ENV", os.getenv("ENVIRONMENT", "development")).lower()
    IS_PRODUCTION = ENVIRONMENT == "production" or os.getenv("VERCEL") == "1" or os.getenv("RENDER") == "true"
    if IS_PRODUCTION and SECRET_KEY == "dev-only-change-this-secret":
        raise RuntimeError("Set a strong SECRET_KEY in the production environment")
    DATA_DIR = Path(os.getenv("DATA_DIR", "/tmp/face-attendance-data" if os.getenv("VERCEL") == "1" else str(BASE_DIR)))
    INSTANCE_DIR = DATA_DIR / "instance"
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(INSTANCE_DIR / 'attendance.db').as_posix()}")
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
    elif DATABASE_URL.startswith("postgresql://"):
        DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024
    WTF_CSRF_TIME_LIMIT = 3600
    WTF_CSRF_SSL_STRICT = False
    WTF_CSRF_TRUSTED_ORIGINS = os.getenv(
        "WTF_CSRF_TRUSTED_ORIGINS", "https://face-attendance-backend-omega.vercel.app"
    ).split(",")
    RATELIMIT_STORAGE_URI = os.getenv("RATELIMIT_STORAGE_URI", "memory://")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
    SESSION_COOKIE_SAMESITE = os.getenv("SESSION_COOKIE_SAMESITE", "None" if SESSION_COOKIE_SECURE else "Lax")
    PERMANENT_SESSION_LIFETIME = int(os.getenv("SESSION_LIFETIME_SECONDS", "28800"))
    CORS_ORIGINS = os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    FACE_CONFIDENCE_THRESHOLD = float(os.getenv("FACE_CONFIDENCE_THRESHOLD", "65"))
    FACE_REQUIRED_SAMPLES = int(os.getenv("FACE_REQUIRED_SAMPLES", "20"))
    FACE_CONFIRMATION_FRAMES = int(os.getenv("FACE_CONFIRMATION_FRAMES", "5"))
    FACE_CONFIRMATION_WINDOW_SECONDS = int(os.getenv("FACE_CONFIRMATION_WINDOW_SECONDS", "15"))
    ATTENDANCE_ABSENCE_TIMEOUT_SECONDS = int(os.getenv("ATTENDANCE_ABSENCE_TIMEOUT_SECONDS", "300"))
    UPLOAD_FOLDER = DATA_DIR / "uploads"
    DATASET_FOLDER = DATA_DIR / "dataset"
    MODEL_FOLDER = DATA_DIR / "trained_models"
    REPORT_FOLDER = DATA_DIR / "reports"
    for _folder in (
        UPLOAD_FOLDER,
        DATASET_FOLDER,
        MODEL_FOLDER,
        REPORT_FOLDER,
        INSTANCE_DIR,
    ):
        _folder.mkdir(parents=True, exist_ok=True)
