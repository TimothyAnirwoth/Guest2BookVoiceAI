from urllib.parse import urlsplit

from fastapi import WebSocket
from twilio.twiml.voice_response import Connect, VoiceResponse


WELCOME_GREETING = (
    "Thank you for calling K Hotels. I'm the hotel's virtual assistant. "
    "How can I help you today?"
)

INITIAL_VOICE_REPLY = (
    "Thank you for that. I can help with hotel enquiries. "
    "What would you like to know?"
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


async def handle_conversation_relay(websocket: WebSocket) -> None:
    """Handle the initial ConversationRelay protocol without an LLM dependency.

    The prompt response is intentionally a temporary transport-spike placeholder.
    It will be replaced by the LangGraph/Groq conversation service in the next
    milestone. Keep responses short because Twilio speaks them aloud.
    """

    await websocket.accept()

    while True:
        event = await websocket.receive_json()
        event_type = event.get("type")

        if event_type == "prompt":
            transcript = str(event.get("voicePrompt", "")).strip()
            if transcript:
                await websocket.send_json(
                    {
                        "type": "text",
                        "token": INITIAL_VOICE_REPLY,
                        "last": True,
                    }
                )
        elif event_type == "interrupt":
            # The LLM streaming/cancellation layer will handle active generation.
            continue
        elif event_type in {"connected", "setup", "dtmf", "error"}:
            # Lifecycle and keypad events are accepted but not acted on in this
            # first transport-only increment.
            continue
