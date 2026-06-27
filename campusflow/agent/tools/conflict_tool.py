from db.database import get_db_session
from db.models import Event, StudentCalendar


def check_conflicts(student_id: str, event_id: str) -> str:
    """
    Checks whether an event's time slot conflicts with any existing
    entries in the student's personal calendar.
    Returns a human-readable conflict report or clear confirmation.
    """
    session = get_db_session()

    target_event = session.query(Event).filter(Event.id == event_id).first()
    if not target_event:
        session.close()
        return f"Event ID '{event_id}' not found in the database."

    event_title = target_event.title
    event_start_time = target_event.start_time
    event_end_time = target_event.end_time

    # Find any calendar blocks that overlap
    conflicts = session.query(StudentCalendar).filter(
        StudentCalendar.student_id == student_id,
        StudentCalendar.start_time < event_end_time,
        StudentCalendar.end_time   > event_start_time,
    ).all()
    session.close()

    if not conflicts:
        return (
            f"No conflicts found! '{event_title}' "
            f"({event_start_time.strftime('%d %b %Y, %H:%M')} - "
            f"{event_end_time.strftime('%H:%M')}) "
            f"is free in your schedule."
        )

    conflict_lines = [
        f"  Conflict with: '{c.title}' "
        f"({c.start_time.strftime('%H:%M')} - {c.end_time.strftime('%H:%M')})"
        for c in conflicts
    ]
    return (
        f"Schedule Conflict Detected for '{event_title}':\n"
        + "\n".join(conflict_lines)
    )
