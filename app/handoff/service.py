from app.schemas.enquiry import EnquiryExtraction
from app.schemas.handoff import HandoffCase


def prepare_handoff(
    extraction: EnquiryExtraction,
    call_sid: str | None = None,
) -> HandoffCase | None:
    """Build a staff case only when the extraction explicitly requires handoff."""

    if not extraction.handoff_required:
        return None

    details: list[str] = [f"Guest intent: {extraction.intent.value}."]
    if extraction.stay.check_in:
        details.append(f"Check-in: {extraction.stay.check_in.isoformat()}.")
    if extraction.stay.check_out:
        details.append(f"Check-out: {extraction.stay.check_out.isoformat()}.")
    if extraction.stay.adults is not None:
        details.append(f"Adults: {extraction.stay.adults}.")
    if extraction.stay.children is not None:
        details.append(f"Children: {extraction.stay.children}.")
    if extraction.stay.rooms is not None:
        details.append(f"Rooms requested: {extraction.stay.rooms}.")
    if extraction.service_interest:
        details.append(f"Service: {extraction.service_interest}.")
    if extraction.special_requests:
        details.append(f"Special requests: {'; '.join(extraction.special_requests)}.")
    if extraction.missing_information:
        details.append(
            f"Still needed: {', '.join(extraction.missing_information)}."
        )

    return HandoffCase(
        call_sid=call_sid,
        intent=extraction.intent,
        reason=extraction.handoff_reason or "Staff assistance is required.",
        summary=" ".join(details),
        guest=extraction.guest,
        stay=extraction.stay,
        service_interest=extraction.service_interest,
        special_requests=extraction.special_requests,
        missing_information=extraction.missing_information,
    )
