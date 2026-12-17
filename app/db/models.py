from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Property(Base):
    __tablename__ = "properties"
    __table_args__ = {"schema": "voice"}

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    slug: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Call(Base):
    __tablename__ = "calls"
    __table_args__ = (
        CheckConstraint(
            "status IN ('in_progress', 'completed', 'failed')",
            name="ck_calls_status",
        ),
        CheckConstraint(
            "ended_at IS NULL OR ended_at >= started_at",
            name="ck_calls_ended_after_started",
        ),
        Index("calls_property_started_idx", "property_id", "started_at"),
        {"schema": "voice"},
    )

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    property_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("voice.properties.id"), nullable=False
    )
    call_sid: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, server_default="in_progress")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    extraction: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Enquiry(Base):
    __tablename__ = "enquiries"
    __table_args__ = (
        UniqueConstraint("call_id", name="uq_enquiries_call_id"),
        CheckConstraint(
            "intent IN ('accommodation', 'dining', 'spa', 'event', 'general', 'unknown')",
            name="ck_enquiries_intent",
        ),
        CheckConstraint(
            "adults IS NULL OR adults BETWEEN 1 AND 30",
            name="ck_enquiries_adults",
        ),
        CheckConstraint(
            "children IS NULL OR children BETWEEN 0 AND 30",
            name="ck_enquiries_children",
        ),
        CheckConstraint(
            "rooms IS NULL OR rooms BETWEEN 1 AND 20",
            name="ck_enquiries_rooms",
        ),
        CheckConstraint(
            "confidence BETWEEN 0 AND 1",
            name="ck_enquiries_confidence",
        ),
        CheckConstraint(
            "outcome IN ('enquiry', 'reservation_request')",
            name="ck_enquiries_outcome",
        ),
        CheckConstraint(
            "status IN ('new', 'qualified', 'reservation_requested', "
            "'awaiting_staff_confirmation', 'confirmed', 'declined', 'cancelled')",
            name="ck_enquiries_status",
        ),
        CheckConstraint(
            "check_in IS NULL OR check_out IS NULL OR check_out > check_in",
            name="ck_enquiries_stay_dates",
        ),
        Index("enquiries_property_status_created_idx", "property_id", "status", "created_at"),
        {"schema": "voice"},
    )

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    property_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("voice.properties.id"), nullable=False
    )
    call_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("voice.calls.id", ondelete="CASCADE"), nullable=False
    )
    guest_full_name: Mapped[str | None] = mapped_column(String)
    guest_phone: Mapped[str | None] = mapped_column(String)
    guest_email: Mapped[str | None] = mapped_column(String)
    intent: Mapped[str] = mapped_column(String, nullable=False)
    check_in: Mapped[date | None] = mapped_column(Date)
    check_out: Mapped[date | None] = mapped_column(Date)
    adults: Mapped[int | None] = mapped_column(Integer)
    children: Mapped[int | None] = mapped_column(Integer)
    rooms: Mapped[int | None] = mapped_column(Integer)
    room_preferences: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    service_interest: Mapped[str | None] = mapped_column(String)
    special_requests: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    missing_information: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    outcome: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, server_default="new")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class HandoffCase(Base):
    __tablename__ = "handoff_cases"
    __table_args__ = (
        CheckConstraint(
            "priority IN ('normal', 'high', 'urgent')",
            name="ck_handoffs_priority",
        ),
        CheckConstraint(
            "status IN ('prepared', 'pending', 'assigned', 'resolved', 'cancelled')",
            name="ck_handoffs_status",
        ),
        Index("handoffs_property_status_created_idx", "property_id", "status", "created_at"),
        {"schema": "voice"},
    )

    id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    property_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("voice.properties.id"), nullable=False
    )
    call_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("voice.calls.id", ondelete="CASCADE"), nullable=False,
        unique=True,
    )
    enquiry_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        ForeignKey("voice.enquiries.id", ondelete="CASCADE"),
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    priority: Mapped[str] = mapped_column(String, nullable=False, server_default="normal")
    status: Mapped[str] = mapped_column(String, nullable=False, server_default="prepared")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
