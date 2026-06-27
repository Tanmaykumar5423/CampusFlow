from db.database import get_db_session
from db.models import EmailDigest
from sqlalchemy import and_, or_
from typing import Optional
from datetime import datetime


def search_emails(
    query:     Optional[str] = None,
    sender:    Optional[str] = None,
    date_from: Optional[str] = None,
    limit:     int = 5,
) -> str:
    """
    Searches parsed official email digests stored in the database.
    Useful for finding announcements, policy updates, or deadlines
    sent by departments, admin, or faculty offices.
    """
    session = get_db_session()
    q       = session.query(EmailDigest)

    if query and query.strip():
        q_str = query.strip()
        q = q.filter(
            or_(
                EmailDigest.subject.ilike(f"%{q_str}%"),
                EmailDigest.body_text.ilike(f"%{q_str}%"),
            )
        )

    if sender and sender.strip():
        q = q.filter(EmailDigest.sender.ilike(f"%{sender.strip()}%"))

    if date_from and date_from.strip():
        try:
            df_str = date_from.strip()
            if len(df_str) == 10:
                dt_from = datetime.strptime(df_str, "%Y-%m-%d")
            else:
                dt_from = datetime.fromisoformat(df_str)
            q = q.filter(EmailDigest.received_at >= dt_from)
        except ValueError as e:
            session.close()
            return f"[ERROR] Invalid date_from format: {date_from}. Use YYYY-MM-DD or ISO 8601."

    emails = q.order_by(EmailDigest.received_at.desc()).limit(limit).all()
    session.close()

    if not emails:
        return "No matching emails found in the official digest archive."

    results = []
    for email in emails:
        results.append(
            f"FROM: {email.sender}\n"
            f"SUBJECT: {email.subject}\n"
            f"DATE: {email.received_at.strftime('%d %b %Y')}\n"
            f"SUMMARY: {email.body_text[:500]}..."
        )

    return "\n\n---\n\n".join(results)
