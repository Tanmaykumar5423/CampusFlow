from db.database import get_db_session
from db.models import Event, Registration
from datetime import datetime


def register_event(student_id: str, event_id: str, confirm: bool = False) -> str:
    """
    Registers a student for an event. Requires confirm=True to actually
    write the registration. The agent should only call with confirm=True
    when the student has explicitly requested registration.
    """
    if not confirm:
        return (
            "Registration not executed - confirm=False. "
            "Ask the student to explicitly confirm before calling with confirm=True."
        )

    session = get_db_session()

    # Validate event
    event = session.query(Event).filter(Event.id == event_id).first()
    if not event:
        session.close()
        return f"❌ Event ID '{event_id}' not found."

    if not event.registration_open:
        session.close()
        return f"❌ Registration for '{event.title}' is currently closed."

    if event.registered_count >= event.max_capacity:
        session.close()
        return f"❌ '{event.title}' is at full capacity ({event.max_capacity} registrations)."

    # Check for duplicate registration
    existing = session.query(Registration).filter(
        Registration.student_id == student_id,
        Registration.event_id   == event_id,
    ).first()

    if existing:
        session.close()
        return f"⚠️ You are already registered for '{event.title}'."

    # Write registration
    reg = Registration(
        student_id    = student_id,
        event_id      = event_id,
        registered_at = datetime.utcnow(),
        status        = "confirmed",
    )
    event.registered_count += 1

    event_title = event.title
    event_start_time = event.start_time
    event_venue = event.venue

    session.add(reg)
    session.commit()
    session.close()

    return (
        f"✅ Successfully registered for '{event_title}'!\n"
        f"   Date: {event_start_time.strftime('%A, %d %b %Y at %H:%M')}\n"
        f"   Venue: {event_venue}\n"
        f"   A confirmation has been saved to your profile."
    )
