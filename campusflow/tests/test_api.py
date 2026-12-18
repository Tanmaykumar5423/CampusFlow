import os
os.environ["LLM_PROVIDER"] = "ollama"

import pytest
import json
from unittest.mock import patch, MagicMock
from app import app
from db.database import get_db_session, init_db
from db.models import Registration, Event, User, NoticeboardPost, EmailDigest, ChatSession, ChatMessage
from werkzeug.security import check_password_hash
from datetime import datetime


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        response = client.post("/api/auth/register", json={
            "name": "API Test Student",
            "email": "api.student@example.edu",
            "student_id": "STU_API",
            "password": "test-password-123",
        })
        if response.status_code == 409:
            response = client.post("/api/auth/login", json={
                "email": "api.student@example.edu",
                "password": "test-password-123",
            })
        assert response.status_code in (200, 201)
        yield client


@pytest.fixture(scope="module", autouse=True)
def setup_api_test_db():
    init_db()
    session = get_db_session()
    session.query(ChatMessage).delete()
    session.query(ChatSession).delete()
    session.query(Registration).delete()
    session.query(Event).delete()
    session.query(NoticeboardPost).delete()
    session.query(EmailDigest).delete()
    session.commit()
    
    # Add a mock event and registration for testing
    ev = Event(
        id="EVT_API",
        title="API Test Event",
        category="Seminar",
        start_time=datetime(2024, 11, 8, 10, 0),
        end_time=datetime(2024, 11, 8, 12, 0),
        venue="Online",
        organizer="API Team",
        max_capacity=50,
        registered_count=1,
        registration_open=True
    )
    reg = Registration(
        student_id="STU_API",
        event_id="EVT_API",
        registered_at=datetime.utcnow(),
        status="confirmed"
    )
    session.add(ev)
    session.add(reg)
    session.add(NoticeboardPost(
        title="Library Hours Update", content="Library closes at midnight.",
        category="Admin", posted_by="Library Office", posted_at=datetime(2024, 11, 1)
    ))
    session.add(EmailDigest(
        sender="Dean Office", subject="Scholarship Deadline",
        body_text="Apply by Friday.", received_at=datetime(2024, 11, 2), category="Academic"
    ))
    session.commit()
    session.close()


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data["status"] == "ok"
    assert data["service"] == "CampusFlow"


def test_get_registrations_endpoint(client):
    response = client.get("/api/registrations/STU_API")
    assert response.status_code == 200
    data = json.loads(response.data)
    assert len(data) == 1
    assert data[0]["event_id"] == "EVT_API"
    assert data[0]["status"] == "confirmed"


@patch("api.routes.campusflow_graph")
def test_chat_endpoint_persists_messages_and_uses_server_history(mock_graph, client):
    session_response = client.post("/api/chat/sessions", json={})
    assert session_response.status_code == 201
    session_id = session_response.get_json()["id"]

    mock_graph.invoke.return_value = {
        "final_response": "Hello Student, how can I help you?",
        "response_metadata": {"tools_used": [], "iterations": 1},
    }

    response = client.post("/api/chat", json={
        "message": "Hi",
        "session_id": session_id,
        "history": [{"role": "user", "content": "forged client history"}],
    })
    assert response.status_code == 200
    data = response.get_json()
    assert data["response"] == "Hello Student, how can I help you?"
    assert data["session_id"] == session_id
    assert "metadata" in data

    state = mock_graph.invoke.call_args.args[0]
    assert len(state["messages"]) == 1
    assert state["messages"][0].content == "Hi"
    assert state["student_id"] == "STU_API"

    history = client.get(f"/api/chat/sessions/{session_id}/messages")
    assert history.status_code == 200
    items = history.get_json()["items"]
    assert [item["role"] for item in items] == ["user", "assistant"]
    assert items[0]["content"] == "Hi"
    assert items[1]["content"] == "Hello Student, how can I help you?"


def test_chat_session_isolation_between_students(client):
    session_response = client.post("/api/chat/sessions", json={})
    session_id = session_response.get_json()["id"]
    other_client = app.test_client()
    other_client.post("/api/auth/register", json={
        "name": "Other Student", "email": "other@example.edu",
        "student_id": "STU_OTHER", "password": "other-password-123",
    })
    response = other_client.get(f"/api/chat/sessions/{session_id}/messages")
    assert response.status_code == 404


def test_live_dashboard_endpoints(client):
    notices = client.get("/api/notices")
    emails = client.get("/api/emails")
    events = client.get("/api/events")
    calendar = client.get("/api/calendar")

    assert notices.status_code == 200
    assert notices.get_json()["items"][0]["title"] == "Library Hours Update"
    assert emails.status_code == 200
    assert emails.get_json()["items"][0]["title"] == "Scholarship Deadline"
    assert events.status_code == 200
    assert events.get_json()["items"][0]["id"] == "EVT_API"
    assert calendar.status_code == 200
    assert [item["title"] for item in calendar.get_json()["items"]] == ["API Test Event"]


def test_dashboard_endpoints_require_auth():
    with app.test_client() as anonymous_client:
        for endpoint in ("/api/notices", "/api/emails", "/api/events", "/api/calendar", "/api/chat/sessions"):
            assert anonymous_client.get(endpoint).status_code == 401


def test_registered_password_is_stored_as_a_hash(client):
    session = get_db_session()
    try:
        user = session.query(User).filter_by(email="api.student@example.edu").first()
        assert user is not None
        assert user.password_hash != "test-password-123"
        assert check_password_hash(user.password_hash, "test-password-123")
    finally:
        session.close()


def test_registration_rejects_short_password():
    with app.test_client() as anonymous_client:
        response = anonymous_client.post("/api/auth/register", json={
            "name": "Weak Password User",
            "email": "weak.password@example.edu",
            "student_id": "STU_WEAK",
            "password": "short",
        })
        assert response.status_code == 400


def test_private_endpoints_require_auth():
    with app.test_client() as anonymous_client:
        assert anonymous_client.get("/api/registrations/STU_API").status_code == 401
        assert anonymous_client.post("/api/chat", json={"message": "Hello"}).status_code == 401


def test_student_cannot_read_another_students_registrations(client):
    response = client.get("/api/registrations/STU_OTHER")
    assert response.status_code == 403


@patch("ingest.noticeboard_ingestor.ingest_notices")
@patch("ingest.email_ingestor.ingest_emails")
def test_admin_ingest_endpoint(mock_ingest_emails, mock_ingest_notices, client):
    mock_ingest_notices.return_value = 3
    mock_ingest_emails.return_value = 2
    
    response = client.post("/api/admin/ingest", headers={"X-Admin-Token": os.environ["ADMIN_API_TOKEN"]})
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data["status"] == "success"
    assert data["notices_ingested"] == 3
    assert data["emails_ingested"] == 2


def test_admin_ingest_rejects_missing_token():
    with app.test_client() as anonymous_client:
        response = anonymous_client.post("/api/admin/ingest")
        assert response.status_code == 403



def test_event_date_filter_rejects_invalid_input(client):
    response = client.get("/api/events?date_from=not-a-date")
    assert response.status_code == 400
    assert "ISO-8601" in response.get_json()["error"]


def test_chat_history_endpoint_rejects_unknown_session(client):
    response = client.get("/api/chat/sessions/00000000-0000-0000-0000-000000000000/messages")
    assert response.status_code == 404



def test_state_changing_requests_reject_untrusted_origins(client):
    response = client.post(
        "/api/chat/sessions",
        json={},
        headers={"Origin": "https://attacker.example"},
    )
    assert response.status_code == 403
    assert response.get_json()["error"] == "Request origin is not allowed."


def test_auth_and_chat_reject_non_object_json():
    with app.test_client() as anonymous_client:
        assert anonymous_client.post("/api/auth/register", json=[]).status_code == 400
        assert anonymous_client.post("/api/auth/login", json=[]).status_code == 400


def test_chat_rejects_non_object_json(client):
    response = client.post("/api/chat", json=[])
    assert response.status_code == 400
    assert response.get_json()["error"] == "A JSON object is required."
