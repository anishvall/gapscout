from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    users: Mapped[list[User]] = relationship(back_populates="organization")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("email", name="uq_users_email"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), default="")
    role: Mapped[str] = mapped_column(String(50), default="owner")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    organization: Mapped[Organization] = relationship(back_populates="users")


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)  # csv, json, synthetic_seed
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    record_count: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0)
    provenance_note: Mapped[str] = mapped_column(Text, default="")
    license_note: Mapped[str] = mapped_column(Text, default="")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    businesses: Mapped[list[Business]] = relationship(back_populates="dataset")
    reviews: Mapped[list[Review]] = relationship(back_populates="dataset")


class Business(Base):
    __tablename__ = "businesses"
    __table_args__ = (
        UniqueConstraint("org_id", "dataset_id", "name", "city", name="uq_business_identity"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True, nullable=False)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    industry: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    city: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    zip_code: Mapped[str | None] = mapped_column(String(10), index=True)
    address: Mapped[str | None] = mapped_column(String(255))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)

    dataset: Mapped[Dataset] = relationship(back_populates="businesses")
    reviews: Mapped[list[Review]] = relationship(back_populates="business")


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("org_id", "dataset_id", "content_hash", name="uq_review_dedup"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True, nullable=False)
    dataset_id: Mapped[str] = mapped_column(ForeignKey("datasets.id"), index=True, nullable=False)
    business_id: Mapped[str] = mapped_column(ForeignKey("businesses.id"), index=True, nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(120))
    text: Mapped[str] = mapped_column(Text, nullable=False)
    rating: Mapped[float | None] = mapped_column(Float)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    source: Mapped[str] = mapped_column(String(80), default="import")
    source_url: Mapped[str | None] = mapped_column(String(500))
    city: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    zip_code: Mapped[str | None] = mapped_column(String(10), index=True)
    industry: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    dataset: Mapped[Dataset] = relationship(back_populates="reviews")
    business: Mapped[Business] = relationship(back_populates="reviews")
    classification: Mapped[ReviewClassification | None] = relationship(
        back_populates="review", uselist=False
    )


class ReviewClassification(Base):
    __tablename__ = "review_classifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True, nullable=False)
    review_id: Mapped[str] = mapped_column(ForeignKey("reviews.id"), unique=True, nullable=False)
    sentiment: Mapped[str] = mapped_column(String(20), default="neutral")
    sentiment_score: Mapped[float] = mapped_column(Float, default=0.0)
    aspects: Mapped[dict] = mapped_column(JSON, default=dict)
    complaints: Mapped[list] = mapped_column(JSON, default=list)
    requests: Mapped[list] = mapped_column(JSON, default=list)
    unmet_needs: Mapped[list] = mapped_column(JSON, default=list)
    purchase_intent: Mapped[str] = mapped_column(String(20), default="unknown")
    willingness_to_pay: Mapped[bool] = mapped_column(Boolean, default=False)
    travel_minutes: Mapped[int | None] = mapped_column(Integer)
    competitor_weaknesses: Mapped[list] = mapped_column(JSON, default=list)
    explicit_statements: Mapped[list] = mapped_column(JSON, default=list)
    inferred_conclusions: Mapped[list] = mapped_column(JSON, default=list)
    classifier_version: Mapped[str] = mapped_column(String(40), default="lexicon-v1")

    review: Mapped[Review] = relationship(back_populates="classification")


class Analysis(Base):
    __tablename__ = "analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    dataset_id: Mapped[str | None] = mapped_column(ForeignKey("datasets.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str | None] = mapped_column(String(120))
    zip_code: Mapped[str | None] = mapped_column(String(10))
    radius_miles: Mapped[float] = mapped_column(Float, default=10.0)
    industry: Mapped[str] = mapped_column(String(80), default="any")
    budget: Mapped[float | None] = mapped_column(Float)
    min_earnings: Mapped[float | None] = mapped_column(Float)
    max_employees: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(40), default="pending")
    saved: Mapped[bool] = mapped_column(Boolean, default=False)
    record_count: Mapped[int] = mapped_column(Integer, default=0)
    results: Mapped[dict] = mapped_column(JSON, default=dict)
    limitations: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SavedSearch(Base):
    __tablename__ = "saved_searches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GeoSnapshot(Base):
    """Cached live geographic ingest. Global reference data, not tenant reviews."""

    __tablename__ = "geo_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    snapshot_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    data_origin: Mapped[str] = mapped_column(String(40), default="real_public", nullable=False)
    retrieved_at: Mapped[str] = mapped_column(String(40), nullable=False)
    record_counts: Mapped[dict] = mapped_column(JSON, default=dict)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    attribution_footer: Mapped[list] = mapped_column(JSON, default=list)
    limitations: Mapped[list] = mapped_column(JSON, default=list)
    fetch_commands: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GeoMarket(Base):
    __tablename__ = "geo_markets"
    __table_args__ = (UniqueConstraint("snapshot_id", "city", name="uq_geo_market_city"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("geo_snapshots.id"), index=True, nullable=False)
    city: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    data_origin: Mapped[str] = mapped_column(String(40), default="real_public", nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)


class GeoIndustryStat(Base):
    __tablename__ = "geo_industry_stats"
    __table_args__ = (UniqueConstraint("snapshot_id", "city", "industry", name="uq_geo_industry_city"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("geo_snapshots.id"), index=True, nullable=False)
    city: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    industry: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    data_origin: Mapped[str] = mapped_column(String(40), default="real_public", nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)


class GeoBoundary(Base):
    __tablename__ = "geo_boundaries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("geo_snapshots.id"), index=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # city | zip
    name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    data_origin: Mapped[str] = mapped_column(String(40), default="real_public", nullable=False)
    geojson: Mapped[dict] = mapped_column(JSON, default=dict)


class GeoCompetitor(Base):
    """Real Overture place. Never joined to synthetic review businesses."""

    __tablename__ = "geo_competitors"
    __table_args__ = (UniqueConstraint("snapshot_id", "overture_id", name="uq_geo_competitor_overture"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("geo_snapshots.id"), index=True, nullable=False)
    overture_id: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    industry: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    city: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    zip_code: Mapped[str | None] = mapped_column(String(10), index=True)
    address: Mapped[str | None] = mapped_column(String(255))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    basic_category: Mapped[str | None] = mapped_column(String(120))
    taxonomy_primary: Mapped[str | None] = mapped_column(String(120))
    confidence: Mapped[float | None] = mapped_column(Float)
    data_origin: Mapped[str] = mapped_column(String(40), default="real_public", nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)


class ConsumerFeedbackRecord(Base):
    __tablename__ = "consumer_feedback_records"
    __table_args__ = (UniqueConstraint("org_id", "content_hash", name="uq_consumer_feedback_hash"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    evidence_class: Mapped[str] = mapped_column(String(80), nullable=False)
    data_origin: Mapped[str] = mapped_column(String(40), default="authorized_import", nullable=False)
    commercially_eligible: Mapped[bool] = mapped_column(Boolean, default=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ConsumerSurvey(Base):
    __tablename__ = "consumer_surveys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    industry: Mapped[str] = mapped_column(String(80), default="any")
    city: Mapped[str | None] = mapped_column(String(120))
    postal_code: Mapped[str | None] = mapped_column(String(10))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    questions: Mapped[list] = mapped_column(JSON, default=list)
    disclosure: Mapped[str] = mapped_column(Text, default="")
    distribution_mode: Mapped[str] = mapped_column(String(80), default="manual_founder_controlled")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ConsumerSurveyResponse(Base):
    __tablename__ = "consumer_survey_responses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    survey_id: Mapped[str] = mapped_column(ForeignKey("consumer_surveys.id"), index=True, nullable=False)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True, nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str | None] = mapped_column(String(36), index=True)
    user_id: Mapped[str | None] = mapped_column(String(36), index=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
