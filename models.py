"""ORM models for the ATS."""
from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Text, DateTime, ForeignKey, Boolean, JSON, Float, Index
)
from sqlalchemy.orm import relationship

from database import Base


class Company(Base):
    __tablename__ = "companies"
    id = Column(Integer, primary_key=True)
    code = Column(String(32), unique=True, nullable=False)   # BSC / METFRAA / CRAYON
    name = Column(String(255), nullable=False)

    users = relationship("User", back_populates="company")
    candidates = relationship("Candidate", back_populates="company")


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, default="hr")    # hr | super_admin
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=True)  # null => all companies
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    company = relationship("Company", back_populates="users")


class Candidate(Base):
    __tablename__ = "candidates"
    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False, index=True)

    # core indexed fields (mapped from form via "core" key)
    name = Column(String(255), nullable=False, index=True)
    email = Column(String(255), index=True)
    phone = Column(String(64), index=True)
    position = Column(String(255), index=True)
    source = Column(String(64), index=True, default="Other")

    # the full config-driven form payload
    form_data = Column(JSON, default=dict)

    # pipeline
    stage = Column(String(64), nullable=False, default="applied", index=True)

    # stage-specific structured fields
    interview_at = Column(DateTime, nullable=True)
    interview_mode = Column(String(32), nullable=True)       # In-person / Online / Phone
    interviewer = Column(String(255), nullable=True)
    interview_result = Column(String(64), nullable=True)
    joining_date = Column(DateTime, nullable=True)

    # documents on OneDrive
    pdf_url = Column(Text, nullable=True)
    pdf_path = Column(Text, nullable=True)
    resume_url = Column(Text, nullable=True)
    resume_path = Column(Text, nullable=True)

    created_via = Column(String(32), default="public")       # public | manual | import
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    company = relationship("Company", back_populates="candidates")
    history = relationship(
        "StageHistory", back_populates="candidate",
        cascade="all, delete-orphan", order_by="StageHistory.changed_at"
    )


class StageHistory(Base):
    __tablename__ = "stage_history"
    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False, index=True)
    from_stage = Column(String(64))
    to_stage = Column(String(64))
    note = Column(Text)
    changed_by_id = Column(Integer, nullable=True)
    changed_by_name = Column(String(255))
    changed_at = Column(DateTime, default=datetime.utcnow)

    candidate = relationship("Candidate", back_populates="history")


Index("ix_candidate_company_stage", Candidate.company_id, Candidate.stage)
