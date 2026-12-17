import json

import pytest

from app.core.config import Settings
from app.enquiries.extractor import EXTRACTION_PROMPT, GroqEnquiryExtractor
from app.schemas.enquiry import EnquiryIntent


class FakeCompletions:
    def __init__(self, content: str) -> None:
        self.content = content
        self.kwargs = None

    async def create(self, **kwargs):
        self.kwargs = kwargs
        message = type("Message", (), {"content": self.content})()
        choice = type("Choice", (), {"message": message})()
        return type("Response", (), {"choices": [choice]})()


class FakeClient:
    def __init__(self, content: str) -> None:
        completions = FakeCompletions(content)
        self.completions = completions
        self.chat = type("Chat", (), {"completions": completions})()

    async def close(self) -> None:
        return None


@pytest.mark.asyncio
async def test_extractor_returns_validated_reservation_request() -> None:
    payload = {
        "intent": "accommodation",
        "guest": {"full_name": "Jane Doe", "phone": "+256700000000", "email": None},
        "stay": {
            "check_in": "2027-01-10",
            "check_out": "2027-01-12",
            "adults": 2,
            "children": 1,
            "rooms": 1,
            "room_preferences": [],
        },
        "service_interest": None,
        "special_requests": [],
        "missing_information": [],
        "handoff_required": True,
        "handoff_reason": "Staff must verify availability and rates.",
        "confidence": 0.92,
        "outcome": "reservation_request",
    }
    client = FakeClient(json.dumps(payload))
    extractor = GroqEnquiryExtractor(Settings(app_env="test"), client=client)

    result = await extractor.extract(
        [
            {"role": "user", "content": "I'd like to reserve a room for two adults and a child."},
            {"role": "assistant", "content": "What dates would you like?"},
            {
                "role": "user",
                "content": "January 10 to 12, under Jane Doe. Call me on +256700000000.",
            },
        ]
    )

    assert result.intent is EnquiryIntent.ACCOMMODATION
    assert result.outcome == "reservation_request"
    assert result.handoff_required is True
    assert client.completions.kwargs["response_format"] == {"type": "json_object"}
    assert "Never infer missing dates" in EXTRACTION_PROMPT


@pytest.mark.asyncio
async def test_extractor_rejects_model_output_claiming_confirmation() -> None:
    client = FakeClient('{"intent":"accommodation","outcome":"confirmed"}')
    extractor = GroqEnquiryExtractor(Settings(app_env="test"), client=client)

    with pytest.raises(ValueError):
        await extractor.extract([{"role": "user", "content": "Book a room."}])


@pytest.mark.asyncio
async def test_extractor_rejects_empty_history() -> None:
    extractor = GroqEnquiryExtractor(Settings(app_env="test"), client=FakeClient("{}"))

    with pytest.raises(ValueError, match="empty conversation"):
        await extractor.extract([])
