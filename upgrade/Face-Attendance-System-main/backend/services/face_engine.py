import base64
import json
import uuid
from pathlib import Path

import cv2
import numpy as np
from flask import current_app

from extensions import db
from models import FaceSample, Student


def _cascade():
    path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"

    detector = cv2.CascadeClassifier(path)

    if detector.empty():
        raise RuntimeError("OpenCV face detector could not be loaded")

    return detector


def decode_and_crop(image_data):
    if not isinstance(image_data, str):
        raise ValueError("image must be a base64 data URL or base64 string")

    encoded = image_data.split(",", 1)[1] if "," in image_data else image_data

    try:
        raw = base64.b64decode(encoded, validate=True)
    except Exception as exc:
        raise ValueError("Invalid base64 image") from exc

    if len(raw) > 5 * 1024 * 1024:
        raise ValueError("Image exceeds 5 MB")

    arr = np.frombuffer(raw, dtype=np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)

    if frame is None:
        raise ValueError("Unsupported or corrupt image. Upload a JPEG or PNG image")

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    faces = _cascade().detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=5, minSize=(80, 80)
    )

    if len(faces) != 1:
        raise ValueError(
            f"Exactly one clear face must be visible; detected {len(faces)}"
        )

    x, y, w, h = faces[0]

    crop = gray[y : y + h, x : x + w]
    brightness = float(np.mean(crop))
    sharpness = float(cv2.Laplacian(crop, cv2.CV_64F).var())
    if brightness < 30 or brightness > 230:
        raise ValueError("Face image is too dark or overexposed. Improve the lighting and try again")
    if sharpness < 10:
        raise ValueError("Face image is too blurry. Hold the camera steady and try again")

    crop = cv2.resize(crop, (200, 200), interpolation=cv2.INTER_AREA)
    return cv2.equalizeHist(crop)


def save_sample(student, image_data):
    # Process the newly captured face
    face = decode_and_crop(image_data)

    # Check LBPH availability
    if not hasattr(cv2, "face") or not hasattr(cv2.face, "LBPHFaceRecognizer_create"):
        raise RuntimeError(
            "LBPH recognizer is unavailable. " "Install opencv-contrib-python"
        )

    # Load previously registered face samples
    existing_samples = FaceSample.query.all()

    known_faces = []
    known_labels = []

    for sample in existing_samples:
        image_path = Path(sample.file_path)

        if not image_path.exists():
            continue

        existing_face = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)

        if existing_face is not None:
            known_faces.append(cv2.resize(existing_face, (200, 200)))

            known_labels.append(int(sample.student_id))

    # Check if the face is already registered
    # under a different student ID
    if known_faces:
        checker = cv2.face.LBPHFaceRecognizer_create()

        checker.train(known_faces, np.asarray(known_labels, dtype=np.int32))

        matched_id, distance = checker.predict(face)

        threshold = float(current_app.config["FACE_CONFIDENCE_THRESHOLD"])

        if distance <= threshold and int(matched_id) != int(student.id):
            existing_student = db.session.get(Student, int(matched_id))

            if existing_student:
                raise ValueError(
                    "This face is already registered with "
                    f"student ID {existing_student.student_id}. "
                    "Duplicate face registration is not allowed."
                )

    # Save the face sample
    root = Path(current_app.config["DATASET_FOLDER"]) / str(student.id)

    root.mkdir(parents=True, exist_ok=True)

    path = root / f"{uuid.uuid4().hex}.jpg"

    if not cv2.imwrite(str(path), face):
        raise RuntimeError("Could not save face sample")

    sample = FaceSample(student_id=student.id, file_path=str(path))

    db.session.add(sample)

    count = FaceSample.query.filter_by(student_id=student.id).count() + 1

    student.face_registered = count >= current_app.config["FACE_REQUIRED_SAMPLES"]

    if not student.profile_image:
        student.profile_image = str(path)

    db.session.commit()

    return count


def train_model():
    if not hasattr(cv2, "face") or not hasattr(cv2.face, "LBPHFaceRecognizer_create"):
        raise RuntimeError(
            "LBPH recognizer is unavailable. "
            "Install opencv-contrib-python, not opencv-python"
        )

    required = int(current_app.config["FACE_REQUIRED_SAMPLES"])

    ready_students = Student.query.filter_by(face_registered=True).all()

    ready_ids = {student.id for student in ready_students}

    if not ready_ids:
        raise RuntimeError(
            f"No student has completed the required {required} face samples yet"
        )

    faces = []
    labels = []

    valid_counts = {student_id: 0 for student_id in ready_ids}

    samples = FaceSample.query.filter(FaceSample.student_id.in_(ready_ids)).all()

    for sample in samples:
        image_path = Path(sample.file_path)

        image = (
            cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
            if image_path.exists()
            else None
        )

        if image is not None:
            faces.append(cv2.resize(image, (200, 200)))

            labels.append(sample.student_id)

            valid_counts[sample.student_id] += 1

    incomplete = [
        str(student_id)
        for student_id, count in valid_counts.items()
        if count < required
    ]

    if incomplete:
        raise RuntimeError(
            "Some students marked face-ready are missing image files. "
            "Re-capture their samples before training"
        )

    if len(faces) < 2:
        raise RuntimeError(
            "At least two valid face samples are required before training"
        )

    recognizer = cv2.face.LBPHFaceRecognizer_create()

    recognizer.train(faces, np.asarray(labels, dtype=np.int32))

    model_dir = Path(current_app.config["MODEL_FOLDER"])

    model_dir.mkdir(parents=True, exist_ok=True)

    recognizer.write(str(model_dir / "lbph.yml"))

    (model_dir / "trained.json").write_text(
        json.dumps({"samples": len(faces), "students": len(set(labels))}),
        encoding="utf-8",
    )

    return {"samples": len(faces), "students": len(set(labels))}


def model_status():
    folder = Path(current_app.config["MODEL_FOLDER"])

    model = folder / "lbph.yml"
    meta = folder / "trained.json"

    details = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {}

    return {"available": model.exists(), **details}


def recognize(image_data):
    if not hasattr(cv2, "face") or not hasattr(cv2.face, "LBPHFaceRecognizer_create"):
        raise RuntimeError(
            "LBPH recognizer is unavailable. " "Install opencv-contrib-python"
        )

    model_path = Path(current_app.config["MODEL_FOLDER"]) / "lbph.yml"

    if not model_path.exists():
        raise RuntimeError("Recognition model has not been trained yet")

    face = decode_and_crop(image_data)

    recognizer = cv2.face.LBPHFaceRecognizer_create()

    recognizer.read(str(model_path))

    label, distance = recognizer.predict(face)

    threshold = float(current_app.config["FACE_CONFIDENCE_THRESHOLD"])

    student = db.session.get(Student, int(label)) if distance <= threshold else None

    return student, float(distance), threshold
