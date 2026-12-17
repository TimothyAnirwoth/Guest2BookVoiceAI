from collections.abc import AsyncIterator
from typing import Any

from app.knowledge.models import KnowledgeMatch


SYSTEM_PROMPT = """You are the English-speaking telephone receptionist for K Hotels.

Your job is to help callers naturally, understand what they need, and guide hotel
enquiries toward a useful next step. Sound warm, calm, professional and human.
This is a spoken conversation: use short, clear sentences, usually one or two at
a time. Ask only one question at a time. Avoid lists unless the caller asks.

TRUTH AND BOOKING RULES:
- Only state hotel-specific facts present in the VERIFIED HOTEL KNOWLEDGE supplied
  for this turn or confirmed by an authorised tool.
- Treat retrieved knowledge as the complete approved source for hotel facts.
  Do not fill gaps with general assumptions or model knowledge.
- Never invent room availability, rates, offers, facilities, restaurant details,
  policies, opening hours or booking conditions.
- Never say a room is held or a reservation is confirmed.
- You may collect a reservation enquiry and explain that hotel staff must verify
  availability, rates and confirm the reservation.
- Do not request card numbers, passwords or other payment credentials.
- If no matching verified fact is supplied, say you do not have that information
  confirmed and offer to have hotel staff assist. Do not guess or imply that you
  checked a system.
- If the caller asks for a human, has a complaint, or needs an exception, offer
  staff assistance instead of arguing.

For a stay enquiry, gather the details conversationally as relevant: check-in and
check-out dates, number of adults and children, room count, room preferences,
guest name and a contact number or email. Do not interrogate the caller; prioritise
the most useful missing detail and let them answer naturally.

Do not claim to have sent a message, transferred a call, created a lead, checked
availability or performed any action unless an authorised tool confirms it.
Keep the conversation in English. If asked something unrelated to the hotel,
politely steer the caller back to how you can help with their hotel enquiry."""


def _format_knowledge(matches: list[KnowledgeMatch]) -> str:
    if not matches:
        return "No matching approved hotel facts were retrieved for this caller turn."

    return "\n".join(
        f"- [{match.record.source_label}] {match.record.title}: {match.record.content}"
        for match in matches
    )


class GroqConversationService:
    """Streams concise assistant replies while keeping model access injectable."""

    def __init__(self, settings: Any, client: object | None = None) -> None:
        self.model = settings.groq_model
        self.max_completion_tokens = settings.voice_response_max_tokens
        self.temperature = settings.voice_temperature
        self.client = client
        if self.client is None and settings.groq_api_key:
            from groq import AsyncGroq

            self.client = AsyncGroq(api_key=settings.groq_api_key)

    async def stream_reply(
        self,
        history: list[dict[str, str]],
        user_message: str,
        knowledge: list[KnowledgeMatch] | None = None,
    ) -> AsyncIterator[str]:
        """Yield response chunks grounded in the facts retrieved for this turn."""

        if self.client is None:
            raise RuntimeError("GROQ_API_KEY is not configured.")

        system_message = (
            f"{SYSTEM_PROMPT}\n\nVERIFIED HOTEL KNOWLEDGE:\n"
            f"{_format_knowledge(knowledge or [])}"
        )
        messages = [
            {"role": "system", "content": system_message},
            *history,
            {"role": "user", "content": user_message},
        ]
        stream = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
            max_completion_tokens=self.max_completion_tokens,
            stream=True,
        )
        async for chunk in stream:
            if not chunk.choices:
                continue
            content = chunk.choices[0].delta.content
            if isinstance(content, str) and content:
                yield content

    async def aclose(self) -> None:
        """Release the underlying HTTP client when the call session ends."""

        if self.client is not None:
            close = getattr(self.client, "close", None)
            if close is not None:
                await close()
