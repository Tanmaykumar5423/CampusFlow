from functools import wraps

from flask import current_app, g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from config import SESSION_MAX_AGE_SECONDS
from db.database import get_db_session
from db.models import User


COOKIE_NAME = "campusflow_session"


def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="campusflow-auth")


def issue_session(user):
    token = _serializer().dumps({"student_id": user.student_id})
    return token


def set_session_cookie(response, token):
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        secure=current_app.config.get("SESSION_COOKIE_SECURE", False),
        samesite="Strict",
        path="/",
    )
    return response


def clear_session_cookie(response):
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="Lax")
    return response


def require_auth(handler):
    @wraps(handler)
    def wrapped(*args, **kwargs):
        token = request.cookies.get(COOKIE_NAME)
        if not token:
            authorization = request.headers.get("Authorization", "")
            if authorization.startswith("Bearer "):
                token = authorization[7:].strip()
        if not token:
            return jsonify({"error": "Authentication required."}), 401

        try:
            payload = _serializer().loads(token, max_age=SESSION_MAX_AGE_SECONDS)
        except SignatureExpired:
            return jsonify({"error": "Session expired. Please sign in again."}), 401
        except BadSignature:
            return jsonify({"error": "Invalid session."}), 401

        session = get_db_session()
        try:
            user = session.query(User).filter_by(student_id=payload.get("student_id")).first()
            if user is None:
                return jsonify({"error": "Account no longer exists."}), 401
            g.current_user = {
                "student_id": user.student_id,
                "name": user.name,
                "email": user.email,
                "initials": "".join(part[0] for part in user.name.split() if part).upper(),
            }
        finally:
            session.close()
        return handler(*args, **kwargs)
    return wrapped
