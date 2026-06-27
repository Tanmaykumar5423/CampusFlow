import json
import os
from datetime import datetime
from db.database import get_db_session, init_db
from db.models import NoticeboardPost, Event, StudentCalendar
from vector_store.chroma_client import upsert_notice

def ingest_notices() -> int:
    """
    Ingests noticeboard posts from sample_notices.json into SQLite and ChromaDB.
    Also seeds events and student calendars if they are empty.
    Returns the number of notices ingested.
    """
    init_db()  # Ensure database is initialized
    
    # Path to sample_notices.json
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    notices_path = os.path.join(base_dir, "data", "sample_notices.json")
    events_path = os.path.join(base_dir, "data", "sample_events.json")
    
    if not os.path.exists(notices_path):
        print(f"Error: {notices_path} not found.")
        return 0
        
    with open(notices_path, "r", encoding="utf-8") as f:
        notices_data = json.load(f)
        
    session = get_db_session()
    
    # 1. Ingest Notices
    ingested_count = 0
    for notice in notices_data:
        # Check if already exists in SQLite
        existing = session.query(NoticeboardPost).filter(
            NoticeboardPost.title == notice["title"]
        ).first()
        
        posted_at_dt = datetime.fromisoformat(notice.get("date", datetime.utcnow().date().isoformat()))
        
        if not existing:
            post = NoticeboardPost(
                title=notice["title"],
                content=notice["content"],
                category=notice["category"],
                posted_by=notice["posted_by"],
                posted_at=posted_at_dt
            )
            session.add(post)
            session.commit()
            notice_db_id = post.id
        else:
            notice_db_id = existing.id
            
        # Upsert into ChromaDB
        chroma_id = notice.get("id") or f"not-{notice_db_id}"
        metadata = {
            "title": notice["title"],
            "date": notice.get("date", ""),
            "category": notice["category"],
            "posted_by": notice["posted_by"]
        }
        upsert_notice(
            notice_id=str(chroma_id),
            text=notice["content"],
            metadata=metadata
        )
        ingested_count += 1
        
    # 2. Seed Events
    if os.path.exists(events_path):
        with open(events_path, "r", encoding="utf-8") as f:
            events_data = json.load(f)
            
        for ev in events_data:
            existing_ev = session.query(Event).filter(Event.id == ev["id"]).first()
            if not existing_ev:
                new_ev = Event(
                    id=ev["id"],
                    title=ev["title"],
                    description=ev["description"],
                    category=ev["category"],
                    start_time=datetime.fromisoformat(ev["start_time"]),
                    end_time=datetime.fromisoformat(ev["end_time"]),
                    venue=ev["venue"],
                    organizer=ev["organizer"],
                    max_capacity=ev["max_capacity"],
                    registered_count=ev["registered_count"],
                    registration_open=ev["registration_open"]
                )
                session.add(new_ev)
        session.commit()
        
    # 3. Seed Student Calendar for STU001 (Arjun Mehta) and STU002 (Priya Sharma)
    # Check if STU001 calendar is empty
    stu_cal_count = session.query(StudentCalendar).filter(StudentCalendar.student_id == "STU001").count()
    if stu_cal_count == 0:
        calendars = [
            # Arjun Mehta's calendar (STU001)
            StudentCalendar(
                student_id="STU001",
                title="Chemistry Lab",
                start_time=datetime.fromisoformat("2024-11-08T08:00:00"),
                end_time=datetime.fromisoformat("2024-11-08T09:50:00"),
                event_type="Lab"
            ),
            StudentCalendar(
                student_id="STU001",
                title="Advanced Database Lecture",
                start_time=datetime.fromisoformat("2024-11-08T13:00:00"),
                end_time=datetime.fromisoformat("2024-11-08T14:30:00"),
                event_type="Class"
            ),
            StudentCalendar(
                student_id="STU001",
                title="AI Seminar Preparation",
                start_time=datetime.fromisoformat("2024-11-10T15:00:00"),
                end_time=datetime.fromisoformat("2024-11-10T17:00:00"),
                event_type="Personal"
            ),
            # Priya Sharma's calendar (STU002)
            StudentCalendar(
                student_id="STU002",
                title="IoT Workshop Prep",
                start_time=datetime.fromisoformat("2024-11-08T10:30:00"),
                end_time=datetime.fromisoformat("2024-11-08T11:30:00"),
                event_type="Personal"
            )
        ]
        session.add_all(calendars)
        session.commit()

    session.close()
    return ingested_count

if __name__ == "__main__":
    count = ingest_notices()
    print(f"Noticeboard ingestion complete. Ingested {count} notices, seeded events and student calendar.")
