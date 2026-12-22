from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = ""
    organization_name: str = Field(min_length=2, max_length=200)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict[str, Any]


class AnalysisCreate(BaseModel):
    name: str | None = None
    dataset_id: str | None = None
    city: str | None = None
    zip_code: str | None = None
    radius_miles: float = 10.0
    industry: str = "any"
    budget: float | None = None
    min_earnings: float | None = None
    max_employees: int | None = None
    save: bool = False
    scoring_version: str = "v2"
    population: float | None = Field(default=None, gt=0)


class DemandQuery(BaseModel):
    query: str = Field(min_length=3, max_length=500)
    dataset_id: str | None = None
    analysis_id: str | None = None


class CompareRequest(BaseModel):
    business_ids: list[str] = Field(min_length=2, max_length=8)
    dataset_id: str | None = None


class SaveAnalysisRequest(BaseModel):
    name: str | None = None


class DatasetOut(BaseModel):
    id: str
    name: str
    source_type: str
    is_synthetic: bool
    record_count: int
    duplicate_count: int
    provenance_note: str
    license_note: str
    expires_at: datetime | None
    created_at: datetime
    data_origin: str | None = None

    model_config = {"from_attributes": True}
