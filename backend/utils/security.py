from functools import wraps
from flask import jsonify
from flask_login import current_user


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify(success=False, message="Authentication required"), 401
        if current_user.role != "admin":
            return jsonify(success=False, message="Administrator access required"), 403
        return fn(*args, **kwargs)
    return wrapper


def clean_str(value, max_length=150):
    if value is None:
        return None
    value = " ".join(str(value).strip().split())
    return value[:max_length] or None
