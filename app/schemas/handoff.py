from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.enquiry import EnquiryIntent, GuestContact, StayDetails


class HandoffCase(BaseModel):
    """Staff-ready handoff payload; prepared does not mean transferred."""

    call_sid: str | None = None
    intent: EnquiryIntent
    reason: str
    summary: str
    guest: GuestContact
    stay: StayDetails
    service_interest: str | None = None
    special_requests: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    status: Literal["prepared"] = "prepared"
