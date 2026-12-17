from collections.abc import AsyncIterator
from typing import Any

from app.core.config import Settings


SYSTEM_PROMPT = """You are the English-speaking telephone receptionist for K Hotels.

Your job is to help callers naturally, understand what they need, and guide hotel
enquiries toward a useful next step. Sound warm, calm, professional and human.
This is a spoken conversation: use short, clear sentences, usually one or two at
a time. Ask only one question at a time. Avoid lists unless the caller asks.

TRUTH AND BOOKING RULES:
- Only state hotel-specific facts that are explicitly supplied in the conversation
  context or by an authorised tool. No hotel knowledge tool is connected yet.
- Never invent room availability, rates, offers, facilities, restaurant details,
  policies, opening hours or booking conditions.
- Never say a room is held or a reservation is confirmed.
- You may collect a reservation enquiry and explain that hotel staff must verify
  availability, rates and confirm the reservation.
- Do not request card numbers, passwords or other payment credentials.
- If you do not have verified information, say so plainly and offer to have staff
  assist. Do not guess or imply that you checked a system.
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


class GroqConversationService:
    """Streams concise assistant replies while keeping model access injectable."""

    def __init__(self, settings: Settings, client: Any | None = None) -> None:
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
    ) -> AsyncIterator[str]:
        """Yield response text chunks from Groq."""

        if self.client is None:
            raise RuntimeError("GROQ_API_KEY is not configured.")

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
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
