"""Pydantic schemas for API request bodies."""
from typing import Optional, Dict, Any
from pydantic import BaseModel, EmailStr


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class StageChangeIn(BaseModel):
    to_stage: str
    note: Optional[str] = ""
    # optional structured payloads depending on target stage
    interview_at: Optional[str] = None        # ISO datetime
    interview_mode: Optional[str] = None
    interviewer: Optional[str] = None
    interview_result: Optional[str] = None
    joining_date: Optional[str] = None        # ISO date


class CandidateManualIn(BaseModel):
    company_code: str
    source: str = "Other"
    form_data: Dict[str, Any] = {}


class UserIn(BaseModel):
    email: EmailStr
    name: str
    role: str = "hr"                  # hr | super_admin
    company_code: Optional[str] = None
    password: Optional[str] = None    # required on create


class UserUpdateIn(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    company_code: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None
