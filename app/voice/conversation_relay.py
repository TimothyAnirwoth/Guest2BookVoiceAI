import asyncio
import logging
from urllib.parse import urlsplit

from fastapi import WebSocket
from twilio.twiml.voice_response import Connect, VoiceResponse

from app.agent.conversation import GroqConversationService
from app.core.config import Settings, get_settings
from app.enquiries.extractor import GroqEnquiryExtractor
from app.handoff.service import prepare_handoff
from app.knowledge.repository import VerifiedKnowledgeRepository
from app.persistence.calls import CallPersistenceRepository

logger = logging.getLogger(__name__)

WELCOME_GREETING = (
    "Thank you for calling K Hotels. I'm the hotel's virtual assistant. "
    "How can I help you today?"
)

MODEL_FAILURE_REPLY = (
    "I'm sorry, I'm having a little trouble responding right now. "
    "I can take your enquiry for the hotel team to follow up."
)


def build_conversation_relay_twiml(public_url: str) -> str:
    """Build TwiML that connects the call to the app's ConversationRelay socket."""
    parsed = urlsplit(public_url)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("TWILIO_VOICE_PUBLIC_URL must be an absolute HTTPS URL")

    websocket_url = f"wss://{parsed.netloc}/ws/voice"
    response = VoiceResponse()
    connect = Connect()
    connect.conversation_relay(
        url=websocket_url,
        welcome_greeting=WELCOME_GREETING,
        language="en-US",
    )
    response.append(connect)
    return str(response)


async def _send_text(
    websocket: WebSocket,
    text: str,
    *,
    last: bool,
    send_lock: asyncio.Lock,
) -> None:
    async with send_lock:
        await websocket.send_json({"type": "text", "token": text, "last": last})


async def handle_conversation_relay(
    websocket: WebSocket,
    settings: Settings | None = None,
    persistence: CallPersistenceRepository | None = None,
) -> None:
    """Run one isolated, interruptible ConversationRelay conversation."""
    settings = settings or get_settings()
    await websocket.accept()

    service = GroqConversationService(settings)
    history: list[dict[str, str]] = []
    transcript_history: list[dict[str, str]] = []
    knowledge_repository = VerifiedKnowledgeRepository()
    send_lock = asyncio.Lock()
    response_task: asyncio.Task[None] | None = None
    call_sid: str | None = None

    async def respond(transcript: str) -> None:
        response_parts: list[str] = []
        try:
            knowledge = knowledge_repository.search(transcript)
            stream = service.stream_reply(history, transcript, knowledge)
            pending = await anext(stream, None)
            if pending is None:
                raise RuntimeError("The language model returned an empty response.")

            while pending is not None:
                following = await anext(stream, None)
                await _send_text(
                    websocket, pending, last=following is None, send_lock=send_lock
                )
                response_parts.append(pending)
                pending = following

            history.extend(
                [
                    {"role": "user", "content": transcript},
                    {"role": "assistant", "content": "".join(response_parts)},
                ]
            )
            del history[:-settings.voice_max_history_messages]
            transcript_history.append(
                {"role": "assistant", "content": "".join(response_parts)}
            )
        except asyncio.CancelledError:
            if response_parts:
                transcript_history.append(
                    {"role": "assistant", "content": "".join(response_parts)}
                )
            logger.info("Voice response cancelled", extra={"call_sid": call_sid})
            raise
        except Exception:
            logger.exception("Voice model response failed", extra={"call_sid": call_sid})
            await _send_text(
                websocket, MODEL_FAILURE_REPLY, last=True, send_lock=send_lock
            )
            history.extend(
                [
                    {"role": "user", "content": transcript},
                    {"role": "assistant", "content": MODEL_FAILURE_REPLY},
                ]
            )
            del history[:-settings.voice_max_history_messages]
            transcript_history.append(
                {"role": "assistant", "content": MODEL_FAILURE_REPLY}
            )

    try:
        while True:
            event = await websocket.receive_json()
            event_type = event.get("type")

            if event_type == "setup":
                call_sid = event.get("callSid")
                logger.info("ConversationRelay session started", extra={"call_sid": call_sid})
                if call_sid and persistence is not None:
                    try:
                        await persistence.start_call(call_sid, settings.default_property_slug)
                    except Exception:
                        logger.exception(
                            "Call start persistence failed",
                            extra={"call_sid": call_sid},
                        )
            elif event_type == "prompt":
                transcript = str(event.get("voicePrompt", "")).strip()
                if not transcript:
                    continue
                transcript_history.append({"role": "user", "content": transcript})
                if response_task and not response_task.done():
                    response_task.cancel()
                    try:
                        await response_task
                    except asyncio.CancelledError:
                        pass
                response_task = asyncio.create_task(respond(transcript))
            elif event_type == "interrupt":
                if response_task and not response_task.done():
                    response_task.cancel()
                    try:
                        await response_task
                    except asyncio.CancelledError:
                        pass
                logger.info("ConversationRelay interruption", extra={"call_sid": call_sid})
            elif event_type == "error":
                logger.warning(
                    "ConversationRelay reported an error",
                    extra={"call_sid": call_sid, "error_code": event.get("code")},
                )
    finally:
        if response_task and not response_task.done():
            response_task.cancel()
            try:
                await response_task
            except asyncio.CancelledError:
                pass

        outcome = None
        handoff = None
        if transcript_history and settings.groq_api_key:
            extractor = GroqEnquiryExtractor(settings)
            try:
                outcome = await extractor.extract(transcript_history)
                handoff = prepare_handoff(outcome, call_sid)
                logger.info(
                    "Call outcome extracted",
                    extra={
                        "call_sid": call_sid,
                        "intent": outcome.intent.value,
                        "outcome": outcome.outcome,
                        "missing_information": outcome.missing_information,
                        "handoff_required": outcome.handoff_required,
                        "confidence": outcome.confidence,
                    },
                )
                if handoff:
                    logger.info(
                        "Staff handoff prepared",
                        extra={
                            "call_sid": call_sid,
                            "intent": handoff.intent.value,
                            "missing_information": handoff.missing_information,
                        },
                    )
            except Exception:
                logger.exception(
                    "Post-call enquiry extraction failed",
                    extra={"call_sid": call_sid},
                )
            finally:
                await extractor.aclose()

        if call_sid and persistence is not None:
            try:
                await persistence.complete_call(call_sid, outcome, handoff)
            except Exception:
                logger.exception(
                    "Call outcome persistence failed",
                    extra={"call_sid": call_sid},
                )

        await service.aclose()
        logger.info("ConversationRelay session ended", extra={"call_sid": call_sid})
