from sqlalchemy import (
    Column, String, Integer, Boolean, DateTime, Text, ForeignKey
)
from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime

Base = declarative_base()


class Event(Base):
    __tablename__ = "events"
    id               = Column(String, primary_key=True)
    title            = Column(String(200), nullable=False)
    description      = Column(Text)
    category         = Column(String(50))        # Workshop, Sports, Cultural, Academic
    start_time       = Column(DateTime, nullable=False)
    end_time         = Column(DateTime, nullable=False)
    venue            = Column(String(200))
    organizer        = Column(String(100))
    max_capacity     = Column(Integer, default=100)
    registered_count = Column(Integer, default=0)
    registration_open = Column(Boolean, default=True)
    created_at       = Column(DateTime, default=datetime.utcnow)


class Registration(Base):
    __tablename__ = "registrations"
    id            = Column(Integer, primary_key=True, autoincrement=True)
    student_id    = Column(String(50), nullable=False)
    event_id      = Column(String, ForeignKey("events.id"), nullable=False)
    registered_at = Column(DateTime, default=datetime.utcnow)
    status        = Column(String(20), default="confirmed")  # confirmed, cancelled, waitlisted


class EmailDigest(Base):
    __tablename__ = "email_digests"
    id          = Column(Integer, primary_key=True, autoincrement=True)
    sender      = Column(String(200))
    subject     = Column(String(500))
    body_text   = Column(Text)
    received_at = Column(DateTime)
    category    = Column(String(50))   # Academic, Admin, Club, Faculty


class StudentCalendar(Base):
    __tablename__ = "student_calendar"
    id         = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String(50), nullable=False)
    title      = Column(String(200))
    start_time = Column(DateTime, nullable=False)
    end_time   = Column(DateTime, nullable=False)
    event_type = Column(String(50))   # Class, Lab, Personal, Exam


class NoticeboardPost(Base):
    __tablename__ = "noticeboard_posts"
    id         = Column(Integer, primary_key=True, autoincrement=True)
    title      = Column(String(300))
    content    = Column(Text)
    category   = Column(String(50))
    posted_by  = Column(String(100))
    posted_at  = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=True)
