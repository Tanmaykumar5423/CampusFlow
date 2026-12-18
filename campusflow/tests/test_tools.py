import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta
from agent.tools.event_tool import query_events
from agent.tools.email_tool import search_emails
from agent.tools.conflict_tool import check_conflicts
from agent.tools.register_tool import register_event
from agent.tools.noticeboard_tool import search_noticeboard
from agent.nodes.tools_node import tools_node
from db.database import get_db_session, init_db
from db.models import Event, StudentCalendar, Registration, EmailDigest


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    """Initializes the database and seeds it with basic test data once for this module."""
    init_db()
    session = get_db_session()
    
    # Clear existing data to ensure fresh environment
    session.query(Registration).delete()
    session.query(StudentCalendar).delete()
    session.query(Event).delete()
    session.query(EmailDigest).delete()
    session.commit()
    
    # Seed events
    ev1 = Event(
        id="EVT100",
        title="Test Workshop",
        description="A cool testing workshop",
        category="Workshop",
        start_time=datetime(2024, 11, 8, 10, 0),
        end_time=datetime(2024, 11, 8, 12, 0),
        venue="Lab A",
        organizer="CS Dept",
        max_capacity=50,
        registered_count=0,
        registration_open=True
    )
    ev2 = Event(
        id="EVT200",
        title="Closed Seminar",
        description="A restricted seminar",
        category="Seminar",
        start_time=datetime(2024, 11, 10, 14, 0),
        end_time=datetime(2024, 11, 10, 16, 0),
        venue="Auditorium",
        organizer="Math Dept",
        max_capacity=10,
        registered_count=10, # Full capacity
        registration_open=True
    )
    ev3 = Event(
        id="EVT300",
        title="Closed Registration Event",
        description="Event with closed registration",
        category="Seminar",
        start_time=datetime(2024, 11, 11, 14, 0),
        end_time=datetime(2024, 11, 11, 16, 0),
        venue="Hall B",
        organizer="Library",
        max_capacity=10,
        registered_count=2,
        registration_open=False # Closed
    )
    
    # Seed Student calendar
    cal1 = StudentCalendar(
        student_id="STU_TEST",
        title="Regular Class",
        start_time=datetime(2024, 11, 8, 9, 0),
        end_time=datetime(2024, 11, 8, 11, 0), # Overlaps with EVT100 (10:00 - 12:00)
        event_type="Class"
    )
    cal2 = StudentCalendar(
        student_id="STU_TEST",
        title="Evening Lab",
        start_time=datetime(2024, 11, 8, 15, 0),
        end_time=datetime(2024, 11, 8, 17, 0), # No overlap
        event_type="Lab"
    )
    
    # Seed Email Digest
    email = EmailDigest(
        sender="Admin <admin@campus.edu>",
        subject="Important Scholarship Notice",
        body_text="Apply for the merit scholarship by the end of this month.",
        received_at=datetime(2024, 11, 5, 9, 0),
        category="Admin"
    )
    
    session.add_all([ev1, ev2, ev3, cal1, cal2, email])
    session.commit()
    session.close()


def test_query_events():
    # Test query event filter by keyword
    result = query_events(keyword="Test Workshop")
    assert "EVT100" in result
    assert "Test Workshop" in result
    
    # Test filter by category
    result2 = query_events(category="Seminar")
    assert "EVT200" in result2
    assert "EVT300" in result2
    
    # Test no results found
    result3 = query_events(keyword="Nonexistent")
    assert "No events found" in result3


def test_search_emails():
    # Test email search
    result = search_emails(query="Scholarship")
    assert "Scholarship Notice" in result
    assert "admin@campus.edu" in result
    
    # Test no emails found
    result2 = search_emails(query="Nonexistent")
    assert "No matching emails" in result2


def test_check_conflicts():
    # EVT100 is 10:00 to 12:00. cal1 is 9:00 to 11:00. Overlap!
    result = check_conflicts(student_id="STU_TEST", event_id="EVT100")
    assert "Schedule Conflict Detected" in result
    assert "Regular Class" in result
    
    # EVT200 is Nov 10, cal1/cal2 are Nov 8. No conflict!
    result2 = check_conflicts(student_id="STU_TEST", event_id="EVT200")
    assert "No conflicts found" in result2
    assert "is free in your schedule" in result2


def test_register_event():
    # Test registering without confirm
    result = register_event(student_id="STU_TEST", event_id="EVT100", confirm=False)
    assert "confirm=False" in result
    
    # The server independently blocks registration when a calendar conflict exists.
    conflict_result = register_event(student_id="STU_TEST", event_id="EVT100", confirm=True)
    assert "conflicts with your calendar" in conflict_result

    # A student without a conflicting calendar entry can register.
    result2 = register_event(student_id="STU_NEW", event_id="EVT100", confirm=True)
    assert "Successfully registered" in result2

    # A duplicate request must not create another registration.
    duplicate_result = register_event(student_id="STU_NEW", event_id="EVT100", confirm=True)
    assert "already registered" in duplicate_result
    
    # Test registering for full capacity event
    result3 = register_event(student_id="STU_TEST", event_id="EVT200", confirm=True)
    assert "at full capacity" in result3
    
    # Test registering for closed registration event
    result4 = register_event(student_id="STU_TEST", event_id="EVT300", confirm=True)
    assert "currently closed" in result4


@patch("agent.tools.noticeboard_tool.get_collection")
def test_search_noticeboard(mock_get_collection):
    # Mock Chroma collection
    mock_coll = MagicMock()
    mock_coll.query.return_value = {
        "documents": [["Dean announced curfew is 10:30 PM."]],
        "metadatas": [[{"title": "Hostel Rules", "date": "2024-11-01", "category": "Admin"}]],
        "distances": [[0.2]]
    }
    mock_get_collection.return_value = mock_coll
    
    result = search_noticeboard(query="curfew")
    assert "Hostel Rules" in result
    assert "80.0% match" in result # 1 - 0.2 = 0.8
    assert "10:30 PM" in result



def test_tools_node_overrides_model_supplied_student_id():
    from agent.nodes.tools_node import TOOL_REGISTRY

    from unittest.mock import create_autospec
    from agent.tools.register_tool import register_event

    mock_register = create_autospec(register_event, return_value="registration result")
    state = {
        "selected_tool": "register_event",
        "tool_input": {
            "student_id": "STU_ATTACKER",
            "event_id": "EVT100",
            "confirm": False,
        },
        "student_id": "STU_AUTHENTICATED",
        "observations": [],
    }

    with patch.dict(TOOL_REGISTRY, {"register_event": mock_register}):
        result = tools_node(state)

    mock_register.assert_called_once_with(
        student_id="STU_AUTHENTICATED",
        event_id="EVT100",
        confirm=False,
    )
    assert "registration result" in result["observations"][0]
