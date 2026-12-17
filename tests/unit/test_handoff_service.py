from app.handoff.service import prepare_handoff
from app.schemas.enquiry import EnquiryExtraction, EnquiryIntent, StayDetails


def test_prepares_staff_handoff_with_collected_details() -> None:
    extraction = EnquiryExtraction(
        intent=EnquiryIntent.ACCOMMODATION,
        stay=StayDetails(adults=2, children=1, rooms=1),
        missing_information=["check-in date", "check-out date"],
        handoff_required=True,
        handoff_reason="Caller requested a staff member.",
        outcome="reservation_request",
    )

    handoff = prepare_handoff(extraction, call_sid="CA-test")

    assert handoff is not None
    assert handoff.status == "prepared"
    assert handoff.call_sid == "CA-test"
    assert handoff.intent is EnquiryIntent.ACCOMMODATION
    assert "Adults: 2." in handoff.summary
    assert "Still needed: check-in date, check-out date." in handoff.summary


def test_does_not_prepare_handoff_when_not_required() -> None:
    assert prepare_handoff(EnquiryExtraction()) is None
