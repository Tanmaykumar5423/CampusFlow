import hmac
import logging
import re
import uuid
from functools import wraps

from flask import Blueprint, g, jsonify, request
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from agent.graph import campusflow_graph
from agent.state import AgentState
from api.auth import clear_session_cookie, issue_session, require_auth, set_session_cookie
from config import ADMIN_API_TOKEN, FLASK_ENV, REGISTRATION_INVITE_CODE
from db.database import get_db_session
from db.models import Registration, User

api_bp = Blueprint("api", __name__)
logger = logging.getLogger(__name__)


def _public_user(user):
    return {
        "studentId": user.student_id,
        "name": user.name,
        "email": user.email,
        "initials": "".join(part[0] for part in user.name.split() if part).upper(),
    }


@api_bp.route("/auth/register", methods=["POST"])
def register():
    if not request.is_json:
        return jsonify({"error": "Content-Type must be application/json"}), 400
    data = request.get_json() or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    student_id = str(data.get("student_id", "")).strip().upper()
    password = data.get("password", "")

    if FLASK_ENV == "production":
        supplied_invite = str(data.get("invite_code", ""))
        if not REGISTRATION_INVITE_CODE:
            return jsonify({"error": "Registration is disabled until REGISTRATION_INVITE_CODE is configured."}), 503
        if not supplied_invite or not hmac.compare_digest(supplied_invite, REGISTRATION_INVITE_CODE):
            return jsonify({"error": "A valid registration invite code is required."}), 403

    if not name or len(name) > 120:
        return jsonify({"error": "Name is required and must be at most 120 characters."}), 400
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 255:
        return jsonify({"error": "A valid email address is required."}), 400
    if not re.fullmatch(r"STU[A-Z0-9_-]{1,47}", student_id):
        return jsonify({"error": "Student ID must start with STU and contain only letters, numbers, _ or -."}), 400
    if not isinstance(password, str) or len(password) < 8 or len(password) > 128:
        return jsonify({"error": "Password must be between 8 and 128 characters."}), 400

    session = get_db_session()
    try:
        user = User(
            student_id=student_id,
            name=name,
            email=email,
            password_hash=generate_password_hash(password),
        )
        session.add(user)
        session.commit()
        response = jsonify({"user": _public_user(user)})
        return set_session_cookie(response, issue_session(user)), 201
    except IntegrityError:
        session.rollback()
        return jsonify({"error": "That email address or student ID is already registered."}), 409
    finally:
        session.close()


@api_bp.route("/auth/login", methods=["POST"])
def login():
    if not request.is_json:
        return jsonify({"error": "Content-Type must be application/json"}), 400
    data = request.get_json() or {}
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")
    if not email or not isinstance(password, str) or not password:
        return jsonify({"error": "Email and password are required."}), 400

    session = get_db_session()
    try:
        user = session.query(User).filter_by(email=email).first()
        if user is None or not check_password_hash(user.password_hash, password):
            return jsonify({"error": "Invalid email or password."}), 401
        response = jsonify({"user": _public_user(user)})
        return set_session_cookie(response, issue_session(user))
    finally:
        session.close()


@api_bp.route("/auth/me", methods=["GET"])
@require_auth
def auth_me():
    user = g.current_user
    return jsonify({"user": {
        "studentId": user["student_id"],
        "name": user["name"],
        "email": user["email"],
        "initials": user["initials"],
    }})


@api_bp.route("/auth/logout", methods=["POST"])
def logout():
    response = jsonify({"status": "signed_out"})
    return clear_session_cookie(response)


@api_bp.route("/chat", methods=["POST"])
@require_auth
def chat():
    if not request.is_json:
        return jsonify({"error": "Content-Type must be application/json"}), 400

    data = request.get_json() or {}
    message = data.get("message", "")
    if not isinstance(message, str):
        return jsonify({"error": "message must be a string"}), 400
    message = message.strip()
    if not message or len(message) > 4000:
        return jsonify({"error": "message is required and must be at most 4000 characters"}), 400

    session_id = data.get("session_id") or str(uuid.uuid4())
    if not isinstance(session_id, str) or len(session_id) > 100:
        return jsonify({"error": "session_id must be a string of at most 100 characters"}), 400

    from langchain_core.messages import HumanMessage, AIMessage
    history_data = data.get("history", [])
    if not isinstance(history_data, list) or len(history_data) > 50:
        return jsonify({"error": "history must be a list containing at most 50 messages"}), 400

    # The current message is supplied separately. Drop a duplicate trailing copy
    # from older clients before constructing the agent conversation.
    if history_data and isinstance(history_data[-1], dict):
        last = history_data[-1]
        if last.get("role") == "user" and last.get("content") == message:
            history_data = history_data[:-1]

    langchain_messages = []
    for item in history_data:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if not isinstance(content, str) or not content.strip() or len(content) > 4000:
            continue
        if role == "user":
            langchain_messages.append(HumanMessage(content=content))
        elif role == "assistant":
            langchain_messages.append(AIMessage(content=content))
    langchain_messages.append(HumanMessage(content=message))

    initial_state: AgentState = {
        "messages": langchain_messages,
        "student_id": g.current_user["student_id"],
        "student_name": g.current_user["name"],
        "session_id": session_id,
        "current_query": message,
        "tool_calls_made": [],
        "observations": [],
        "iteration_count": 0,
        "next_action": "tool_call",
        "selected_tool": None,
        "tool_input": None,
        "final_response": None,
        "response_metadata": None,
    }

    try:
        final_state = campusflow_graph.invoke(initial_state, {"recursion_limit": 50})
    except Exception:
        logger.exception("Agent graph execution failed")
        return jsonify({"error": "The CampusFlow agent could not complete this request."}), 500

    return jsonify({
        "response": final_state.get("final_response"),
        "session_id": session_id,
        "metadata": final_state.get("response_metadata", {}),
    })


@api_bp.route("/registrations/<student_id>", methods=["GET"])
@require_auth
def get_registrations(student_id: str):
    if student_id != g.current_user["student_id"]:
        return jsonify({"error": "You can only view your own registrations."}), 403
    session = get_db_session()
    try:
        regs = session.query(Registration).filter(
            Registration.student_id == g.current_user["student_id"]
        ).all()
        return jsonify([{
            "event_id": registration.event_id,
            "registered_at": registration.registered_at.isoformat(),
            "status": registration.status,
        } for registration in regs])
    except Exception:
        logger.exception("Failed to retrieve registrations")
        return jsonify({"error": "Failed to retrieve registrations."}), 500
    finally:
        session.close()


@api_bp.route("/health", methods=["GET"])
def health():
    from config import LLM_PROVIDER, OLLAMA_MODEL, GROQ_MODEL
    model_name = GROQ_MODEL if LLM_PROVIDER.lower() == "groq" else OLLAMA_MODEL
    provider_formatted = "Groq Cloud" if LLM_PROVIDER.lower() == "groq" else "Ollama Local"
    return jsonify({
        "status": "ok",
        "service": "CampusFlow",
        "llm_provider": provider_formatted,
        "model_name": model_name,
    })


@api_bp.route("/admin/ingest", methods=["POST"])
def admin_ingest():
    if not ADMIN_API_TOKEN:
        return jsonify({"error": "Admin ingestion is disabled: ADMIN_API_TOKEN is not configured."}), 503
    supplied_token = request.headers.get("X-Admin-Token", "")
    if not supplied_token or not hmac.compare_digest(supplied_token, ADMIN_API_TOKEN):
        return jsonify({"error": "Admin authorization required."}), 403
    try:
        from ingest.noticeboard_ingestor import ingest_notices
        from ingest.email_ingestor import ingest_emails
        count_n = ingest_notices()
        count_e = ingest_emails()
        return jsonify({
            "status": "success",
            "notices_ingested": count_n,
            "emails_ingested": count_e,
        })
    except Exception:
        logger.exception("Admin ingestion failed")
        return jsonify({"status": "error", "message": "Ingestion failed."}), 500
