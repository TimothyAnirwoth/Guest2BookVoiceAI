import pytest

from app.agent.conversation import SYSTEM_PROMPT, GroqConversationService
from app.core.config import Settings
from app.knowledge.repository import VerifiedKnowledgeRepository


class FakeChunk:
    def __init__(self, content: str) -> None:
        delta = type("Delta", (), {"content": content})()
        self.choices = [type("Choice", (), {"delta": delta})()]


class FakeStream:
    def __init__(self, chunks: list[str]) -> None:
        self.chunks = chunks

    def __aiter__(self):
        self.iterator = iter(self.chunks)
        return self

    async def __anext__(self):
        try:
            return FakeChunk(next(self.iterator))
        except StopIteration:
            raise StopAsyncIteration from None


class FakeCompletions:
    def __init__(self) -> None:
        self.kwargs = None

    async def create(self, **kwargs):
        self.kwargs = kwargs
        return FakeStream(["Hello ", "there."])


class FakeClient:
    def __init__(self) -> None:
        self.completions = FakeCompletions()
        self.chat = type("Chat", (), {"completions": self.completions})()

    async def close(self) -> None:
        return None


@pytest.mark.asyncio
async def test_groq_service_streams_response_chunks() -> None:
    client = FakeClient()
    service = GroqConversationService(Settings(app_env="test"), client=client)

    chunks = [
        chunk
        async for chunk in service.stream_reply(
            [{"role": "user", "content": "Hello"}],
            "Can I ask about a stay?",
            VerifiedKnowledgeRepository().search("reservations phone number"),
        )
    ]

    assert chunks == ["Hello ", "there."]
    assert client.completions.kwargs["stream"] is True
    assert client.completions.kwargs["model"] == "openai/gpt-oss-20b"
    system_message = client.completions.kwargs["messages"][0]["content"]
    assert "+256 777 846 000" in system_message
    assert "VERIFIED HOTEL KNOWLEDGE" in system_message


@pytest.mark.asyncio
async def test_groq_service_requires_api_key_or_injected_client() -> None:
    service = GroqConversationService(Settings(app_env="test"))

    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        _ = [chunk async for chunk in service.stream_reply([], "Hello")]


def test_system_prompt_enforces_hybrid_booking_safety() -> None:
    assert "Never invent room availability" in SYSTEM_PROMPT
    assert "reservation is confirmed" in SYSTEM_PROMPT
    assert "Keep the conversation in English" in SYSTEM_PROMPT
