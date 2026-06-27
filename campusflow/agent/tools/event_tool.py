from db.database import get_db_session
from db.models import Event
from typing import Optional
from sqlalchemy import and_, or_


def query_events(
    keyword:   Optional[str] = None,
    date_from: Optional[str] = None,   # ISO format: YYYY-MM-DD
    date_to:   Optional[str] = None,
    category:  Optional[str] = None,
    limit:     int = 10,
) -> str:
    """
    Queries the events SQLite database with optional filters.
    Returns structured event data for the agent to reason over.
    """
    from datetime import datetime

    session = get_db_session()
    query   = session.query(Event)

    if keyword and keyword.strip():
        keyword_str = keyword.strip()
        query = query.filter(
            or_(
                Event.title.ilike(f"%{keyword_str}%"),
                Event.description.ilike(f"%{keyword_str}%"),
                Event.organizer.ilike(f"%{keyword_str}%"),
            )
        )

    if date_from and date_from.strip():
        try:
            # Handle date only format 'YYYY-MM-DD' by converting to datetime or parsing ISO
            df_str = date_from.strip()
            if len(df_str) == 10:
                dt_from = datetime.strptime(df_str, "%Y-%m-%d")
            else:
                dt_from = datetime.fromisoformat(df_str)
            query = query.filter(Event.start_time >= dt_from)
        except ValueError as e:
            session.close()
            return f"[ERROR] Invalid date_from format: {date_from}. Use YYYY-MM-DD or ISO 8601."

    if date_to and date_to.strip():
        try:
            dt_str = date_to.strip()
            if len(dt_str) == 10:
                dt_to = datetime.strptime(dt_str, "%Y-%m-%d")
            else:
                dt_to = datetime.fromisoformat(dt_str)
            query = query.filter(Event.start_time <= dt_to)
        except ValueError as e:
            session.close()
            return f"[ERROR] Invalid date_to format: {date_to}. Use YYYY-MM-DD or ISO 8601."

    if category and category.strip():
        query = query.filter(Event.category.ilike(f"%{category.strip()}%"))

    events = query.order_by(Event.start_time).limit(limit).all()
    session.close()

    if not events:
        return "No events found matching those filters."

    lines = []
    for e in events:
        lines.append(
            f"EVENT ID: {e.id}\n"
            f"  Title:    {e.title}\n"
            f"  Date:     {e.start_time.strftime('%A, %d %b %Y at %H:%M')}\n"
            f"  Venue:    {e.venue}\n"
            f"  Category: {e.category}\n"
            f"  Organizer:{e.organizer}\n"
            f"  Capacity: {e.registered_count}/{e.max_capacity} registered\n"
            f"  Reg Open: {'Yes' if e.registration_open else 'No (Closed)'}"
        )

    return "\n\n".join(lines)
