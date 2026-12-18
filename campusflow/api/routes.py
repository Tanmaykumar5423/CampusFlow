import hmac
import json
import logging
import re
import uuid
from datetime import datetime

from flask import Blueprint, g, jsonify, request
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from agent.graph import campusflow_graph
from agent.state import AgentState
from api.auth import clear_session_cookie, issue_session, require_auth, set_session_cookie
from api.extensions import limiter
from config import ADMIN_API_TOKEN, FLASK_ENV, REGISTRATION_INVITE_CODE
from db.database import get_db_session
from db.models import (
    ChatMessage, ChatSession, EmailDigest, Event, NoticeboardPost,
    Registration, StudentCalendar, User,
)

api_bp = Blueprint("api", __name__)
logger = logging.getLogger(__name__)


def _public_user(user):
    return {
        "studentId": user.student_id,
        "name": user.name,
        "email": user.email,
        "initials": "".join(part[0] for part in user.name.split() if part).upper(),
    }


def _bounded_limit(raw_value, default=25, maximum=100):
    try:
        return max(1, min(int(raw_value), maximum))
    except (TypeError, ValueError):
        return default


def _date_string(value):
    return value.isoformat() if value else None


def _parse_date(value, field_name):
    if not value:
        return None
    try:
        if len(value) == 10:
            parsed = datetime.strptime(value, "%Y-%m-%d")
            if field_name == "date_to":
                return parsed.replace(hour=23, minute=59, second=59, microsecond=999999)
            return parsed
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} must be an ISO-8601 date or datetime.")


@api_bp.route("/auth/register", methods=["POST"])
@limiter.limit("5 per hour")
def register():
    if not request.is_json:
        return jsonify({"error": "Content-Type must be application/json"}), 400
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required."}), 400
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
@limiter.limit("10 per minute")
def login():
    if not request.is_json:
        return jsonify({"error": "Content-Type must be application/json"}), 400
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required."}), 400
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
    return jsonify({"user": {
        "studentId": g.current_user["student_id"],
        "name": g.current_user["name"],
        "email": g.current_user["email"],
        "initials": g.current_user["initials"],
    }})


@api_bp.route("/auth/logout", methods=["POST"])
def logout():
    response = jsonify({"status": "signed_out"})
    return clear_session_cookie(response)


@api_bp.route("/notices", methods=["GET"])
@require_auth
def list_notices():
    query_text = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    session = get_db_session()
    try:
        query = session.query(NoticeboardPost)
        query = query.filter(
            or_(NoticeboardPost.expires_at.is_(None), NoticeboardPost.expires_at > datetime.utcnow())
        )
        if query_text:
            pattern = f"%{query_text}%"
            query = query.filter(or_(
                NoticeboardPost.title.ilike(pattern),
                NoticeboardPost.content.ilike(pattern),
            ))
        if category:
            query = query.filter(NoticeboardPost.category.ilike(f"%{category}%"))
        posts = query.order_by(NoticeboardPost.posted_at.desc()).limit(
            _bounded_limit(request.args.get("limit"))
        ).all()
        return jsonify({"items": [{
            "id": post.id,
            "title": post.title or "Campus notice",
            "desc": (post.content or "")[:220],
            "content": post.content or "",
            "author": post.posted_by or "Campus administration",
            "category": post.category or "General",
            "date": _date_string(post.posted_at),
        } for post in posts]})
    finally:
        session.close()


@api_bp.route("/emails", methods=["GET"])
@require_auth
def list_emails():
    query_text = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    session = get_db_session()
    try:
        query = session.query(EmailDigest)
        if query_text:
            pattern = f"%{query_text}%"
            query = query.filter(or_(
                EmailDigest.subject.ilike(pattern),
                EmailDigest.body_text.ilike(pattern),
                EmailDigest.sender.ilike(pattern),
            ))
        if category:
            query = query.filter(EmailDigest.category.ilike(f"%{category}%"))
        emails = query.order_by(EmailDigest.received_at.desc()).limit(
            _bounded_limit(request.args.get("limit"))
        ).all()
        return jsonify({"items": [{
            "id": email.id,
            "title": email.subject or "Campus email",
            "desc": (email.body_text or "")[:220],
            "content": email.body_text or "",
            "author": email.sender or "Unknown sender",
            "category": email.category or "General",
            "date": _date_string(email.received_at),
        } for email in emails]})
    finally:
        session.close()


@api_bp.route("/events", methods=["GET"])
@require_auth
def list_events():
    query_text = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    status = request.args.get("status", "").strip().lower()
    try:
        date_from = _parse_date(request.args.get("date_from"), "date_from")
        date_to = _parse_date(request.args.get("date_to"), "date_to")
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    session = get_db_session()
    try:
        query = session.query(Event)
        if query_text:
            pattern = f"%{query_text}%"
            query = query.filter(or_(
                Event.title.ilike(pattern),
                Event.description.ilike(pattern),
                Event.organizer.ilike(pattern),
            ))
        if category:
            query = query.filter(Event.category.ilike(f"%{category}%"))
        if date_from:
            query = query.filter(Event.start_time >= date_from)
        if date_to:
            query = query.filter(Event.start_time <= date_to)
        if status == "open":
            query = query.filter(Event.registration_open.is_(True))
        elif status == "closed":
            query = query.filter(Event.registration_open.is_(False))
        events = query.order_by(Event.start_time.asc()).limit(
            _bounded_limit(request.args.get("limit"), maximum=100)
        ).all()
        return jsonify({"items": [{
            "id": event.id,
            "title": event.title,
            "desc": (event.description or "")[:220],
            "content": event.description or "",
            "author": event.organizer or "Campus organizer",
            "category": event.category or "General",
            "date": _date_string(event.start_time),
            "start_time": _date_string(event.start_time),
            "end_time": _date_string(event.end_time),
            "venue": event.venue,
            "registration_open": bool(event.registration_open),
            "registered_count": event.registered_count or 0,
            "max_capacity": event.max_capacity or 0,
        } for event in events]})
    finally:
        session.close()


@api_bp.route("/calendar", methods=["GET"])
@require_auth
def get_calendar():
    student_id = g.current_user["student_id"]
    session = get_db_session()
    try:
        entries = [{
            "id": f"calendar-{item.id}",
            "title": item.title or "Calendar entry",
            "start_time": _date_string(item.start_time),
            "end_time": _date_string(item.end_time),
            "type": item.event_type or "Personal",
            "source": "calendar",
        } for item in session.query(StudentCalendar).filter_by(
            student_id=student_id
        ).order_by(StudentCalendar.start_time.asc()).limit(200).all()]

        registered_events = session.query(Event).join(
            Registration, Registration.event_id == Event.id
        ).filter(Registration.student_id == student_id).all()
        known = {(entry["start_time"], entry["end_time"], entry["title"]) for entry in entries}
        for event in registered_events:
            key = (_date_string(event.start_time), _date_string(event.end_time), event.title)
            if key not in known:
                entries.append({
                    "id": f"event-{event.id}",
                    "title": event.title,
                    "start_time": key[0],
                    "end_time": key[1],
                    "type": "Registered event",
                    "source": "registration",
                })
        entries.sort(key=lambda item: item["start_time"] or "")
        return jsonify({"items": entries})
    finally:
        session.close()


@api_bp.route("/chat/sessions", methods=["GET"])
@require_auth
def list_chat_sessions():
    session = get_db_session()
    try:
        rows = session.query(ChatSession).filter_by(
            student_id=g.current_user["student_id"]
        ).order_by(ChatSession.updated_at.desc()).limit(30).all()
        return jsonify({"items": [{
            "id": row.id,
            "title": row.title,
            "created_at": _date_string(row.created_at),
            "updated_at": _date_string(row.updated_at),
        } for row in rows]})
    finally:
        session.close()


@api_bp.route("/chat/sessions", methods=["POST"])
@require_auth
@limiter.limit("10 per minute")
def create_chat_session():
    session = get_db_session()
    try:
        conversation = ChatSession(
            id=str(uuid.uuid4()),
            student_id=g.current_user["student_id"],
            title="New conversation",
        )
        session.add(conversation)
        session.commit()
        return jsonify({
            "id": conversation.id,
            "title": conversation.title,
            "created_at": _date_string(conversation.created_at),
        }), 201
    finally:
        session.close()


@api_bp.route("/chat/sessions/<session_id>/messages", methods=["GET"])
@require_auth
def get_chat_messages(session_id):
    session = get_db_session()
    try:
        conversation = session.query(ChatSession).filter_by(
            id=session_id,
            student_id=g.current_user["student_id"],
        ).first()
        if conversation is None:
            return jsonify({"error": "Conversation not found."}), 404
        rows = session.query(ChatMessage).filter_by(
            session_id=conversation.id
        ).order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc()).limit(500).all()
        return jsonify({"items": [{
            "id": row.id,
            "role": row.role,
            "content": row.content,
            "metadata": json.loads(row.metadata_json) if row.metadata_json else None,
            "created_at": _date_string(row.created_at),
        } for row in rows]})
    finally:
        session.close()


@api_bp.route("/chat", methods=["POST"])
@require_auth
@limiter.limit("30 per minute")
def chat():
    if not request.is_json:
        return jsonify({"error": "Content-Type must be application/json"}), 400

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required."}), 400
    message = data.get("message", "")
    if not isinstance(message, str):
        return jsonify({"error": "message must be a string"}), 400
    message = message.strip()
    if not message or len(message) > 4000:
        return jsonify({"error": "message is required and must be at most 4000 characters"}), 400

    session_id = data.get("session_id")
    if not isinstance(session_id, str) or not session_id or len(session_id) > 36:
        return jsonify({"error": "A valid chat session_id is required."}), 400

    session = get_db_session()
    try:
        conversation = session.query(ChatSession).filter_by(
            id=session_id,
            student_id=g.current_user["student_id"],
        ).first()
        if conversation is None:
            return jsonify({"error": "Conversation not found."}), 404

        user_message = ChatMessage(
            session_id=conversation.id,
            role="user",
            content=message,
        )
        session.add(user_message)
        if conversation.title == "New conversation":
            conversation.title = message[:80]
        conversation.updated_at = datetime.utcnow()
        session.commit()

        prior_rows = session.query(ChatMessage).filter(
            ChatMessage.session_id == conversation.id,
            ChatMessage.id != user_message.id,
        ).order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc()).limit(50).all()
        prior_rows.reverse()

        from langchain_core.messages import AIMessage, HumanMessage
        langchain_messages = []
        for row in prior_rows:
            if row.role == "user":
                langchain_messages.append(HumanMessage(content=row.content))
            elif row.role == "assistant":
                langchain_messages.append(AIMessage(content=row.content))
        langchain_messages.append(HumanMessage(content=message))

        initial_state: AgentState = {
            "messages": langchain_messages,
            "student_id": g.current_user["student_id"],
            "student_name": g.current_user["name"],
            "session_id": conversation.id,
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

        answer = final_state.get("final_response") or "I couldn't produce a response. Please try again."
        metadata = final_state.get("response_metadata", {}) or {}
        session.add(ChatMessage(
            session_id=conversation.id,
            role="assistant",
            content=answer,
            metadata_json=json.dumps(metadata),
        ))
        conversation.updated_at = datetime.utcnow()
        session.commit()

        return jsonify({
            "response": answer,
            "session_id": conversation.id,
            "metadata": metadata,
        })
    finally:
        session.close()


@api_bp.route("/registrations/<student_id>", methods=["GET"])
@require_auth
def get_registrations(student_id: str):
    if student_id != g.current_user["student_id"]:
        return jsonify({"error": "You can only view your own registrations."}), 403
    session = get_db_session()
    try:
        rows = session.query(Registration, Event).join(
            Event, Registration.event_id == Event.id
        ).filter(Registration.student_id == g.current_user["student_id"]).all()
        return jsonify([{
            "event_id": registration.event_id,
            "event_title": event.title,
            "venue": event.venue,
            "start_time": _date_string(event.start_time),
            "end_time": _date_string(event.end_time),
            "registered_at": _date_string(registration.registered_at),
            "status": registration.status,
        } for registration, event in rows])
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
@limiter.limit("5 per hour")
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
