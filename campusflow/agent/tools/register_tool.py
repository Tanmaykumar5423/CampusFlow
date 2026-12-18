from datetime import datetime

from sqlalchemy.exc import IntegrityError

from db.database import get_db_session
from db.models import Event, Registration, StudentCalendar


def register_event(student_id: str, event_id: str, confirm: bool = False) -> str:
    """Register a student only after explicit confirmation and server-side checks."""
    if not confirm:
        return (
            "Registration not executed - confirm=False. "
            "Ask the student to explicitly confirm before calling with confirm=True."
        )

    session = get_db_session()
    try:
        event = session.query(Event).filter(Event.id == event_id).first()
        if not event:
            return f"❌ Event ID '{event_id}' not found."
        if not event.registration_open:
            return f"❌ Registration for '{event.title}' is currently closed."

        existing = session.query(Registration).filter_by(
            student_id=student_id, event_id=event_id
        ).first()
        if existing:
            return f"⚠️ You are already registered for '{event.title}'."

        conflicts = session.query(StudentCalendar).filter(
            StudentCalendar.student_id == student_id,
            StudentCalendar.start_time < event.end_time,
            StudentCalendar.end_time > event.start_time,
        ).all()
        if conflicts:
            conflict_names = ", ".join(conflict.title or "calendar entry" for conflict in conflicts)
            return (
                f"❌ Registration blocked: '{event.title}' conflicts with your calendar "
                f"({conflict_names}). Resolve the conflict before registering."
            )

        # A conditional SQL UPDATE makes capacity allocation atomic: concurrent
        # requests cannot both increment a full event past max_capacity.
        reserved = session.query(Event).filter(
            Event.id == event_id,
            Event.registration_open.is_(True),
            Event.registered_count < Event.max_capacity,
        ).update(
            {Event.registered_count: Event.registered_count + 1},
            synchronize_session=False,
        )
        if reserved != 1:
            session.rollback()
            session.refresh(event)
            if not event.registration_open:
                return f"❌ Registration for '{event.title}' is currently closed."
            return f"❌ '{event.title}' is at full capacity ({event.max_capacity} registrations)."

        registration = Registration(
            student_id=student_id,
            event_id=event_id,
            registered_at=datetime.utcnow(),
            status="confirmed",
        )
        session.add(registration)
        session.commit()
        return (
            f"✅ Successfully registered for '{event.title}'!\n"
            f"   Date: {event.start_time.strftime('%A, %d %b %Y at %H:%M')}\n"
            f"   Venue: {event.venue}\n"
            "   A confirmation has been saved to your profile."
        )
    except IntegrityError:
        session.rollback()
        return f"⚠️ You are already registered for '{event_id}'."
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
