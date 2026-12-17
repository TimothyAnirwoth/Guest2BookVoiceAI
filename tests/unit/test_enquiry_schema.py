from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas.enquiry import EnquiryExtraction, EnquiryIntent, StayDetails


def test_enquiry_defaults_cannot_claim_booking_confirmation() -> None:
    enquiry = EnquiryExtraction()

    assert enquiry.intent is EnquiryIntent.UNKNOWN
    assert enquiry.outcome == "enquiry"
    assert "confirmed" not in enquiry.model_dump_json().lower()


def test_stay_details_accept_valid_date_range_and_party_size() -> None:
    stay = StayDetails(
        check_in=date(2027, 1, 10),
        check_out=date(2027, 1, 13),
        adults=2,
        children=1,
        rooms=1,
    )

    assert stay.check_out > stay.check_in
    assert stay.adults == 2


def test_stay_details_reject_checkout_on_or_before_checkin() -> None:
    with pytest.raises(ValidationError, match="check_out must be later"):
        StayDetails(check_in=date(2027, 1, 10), check_out=date(2027, 1, 10))


def test_enquiry_rejects_unknown_fields_and_outcome_values() -> None:
    with pytest.raises(ValidationError):
        EnquiryExtraction(outcome="confirmed")
    with pytest.raises(ValidationError):
        EnquiryExtraction(unapproved_booking_flag=True)
