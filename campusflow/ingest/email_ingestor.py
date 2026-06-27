import json
import os
from datetime import datetime
from db.database import get_db_session, init_db
from db.models import EmailDigest

def ingest_emails() -> int:
    """
    Ingests official email digests from sample_emails.json into the SQLite database.
    Returns the number of emails ingested.
    """
    init_db()  # Ensure database is initialized
    
    # Path to sample_emails.json
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    emails_path = os.path.join(base_dir, "data", "sample_emails.json")
    
    if not os.path.exists(emails_path):
        print(f"Error: {emails_path} not found.")
        return 0
        
    with open(emails_path, "r", encoding="utf-8") as f:
        emails_data = json.load(f)
        
    session = get_db_session()
    
    ingested_count = 0
    for em in emails_data:
        # Check if already exists based on sender, subject and received_at
        received_at_dt = datetime.fromisoformat(em["received_at"])
        existing = session.query(EmailDigest).filter(
            EmailDigest.sender == em["sender"],
            EmailDigest.subject == em["subject"],
            EmailDigest.received_at == received_at_dt
        ).first()
        
        if not existing:
            digest = EmailDigest(
                sender=em["sender"],
                subject=em["subject"],
                body_text=em["body_text"],
                received_at=received_at_dt,
                category=em.get("category", "General")
            )
            session.add(digest)
            ingested_count += 1
            
    session.commit()
    session.close()
    return ingested_count

if __name__ == "__main__":
    count = ingest_emails()
    print(f"Email ingestion complete. Ingested {count} emails.")
