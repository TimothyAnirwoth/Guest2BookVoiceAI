from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator


class EnquiryIntent(StrEnum):
    ACCOMMODATION = "accommodation"
    DINING = "dining"
    SPA = "spa"
    EVENT = "event"
    GENERAL = "general"
    UNKNOWN = "unknown"


class StayDetails(BaseModel):
    """Optional stay requirements extracted from a caller conversation."""

    check_in: date | None = None
    check_out: date | None = None
    adults: int | None = Field(default=None, ge=1, le=30)
    children: int | None = Field(default=None, ge=0, le=30)
    rooms: int | None = Field(default=None, ge=1, le=20)
    room_preferences: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_stay_dates(self) -> "StayDetails":
        if self.check_in and self.check_out and self.check_out <= self.check_in:
            raise ValueError("check_out must be later than check_in")
        return self


class GuestContact(BaseModel):
    """Contact details voluntarily supplied by a caller."""

    full_name: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=40)
    email: EmailStr | None = None


class EnquiryExtraction(BaseModel):
    """Structured call outcome; it cannot represent a confirmed booking."""

    model_config = ConfigDict(extra="forbid")

    intent: EnquiryIntent = EnquiryIntent.UNKNOWN
    guest: GuestContact = Field(default_factory=GuestContact)
    stay: StayDetails = Field(default_factory=StayDetails)
    service_interest: str | None = Field(default=None, max_length=120)
    special_requests: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    handoff_required: bool = False
    handoff_reason: str | None = Field(default=None, max_length=240)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    outcome: Literal["enquiry", "reservation_request"] = "enquiry"
