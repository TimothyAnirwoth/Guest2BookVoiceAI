from urllib.parse import parse_qsl, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response

from app.core.config import Settings, get_settings
from app.voice.conversation_relay import (
    build_conversation_relay_twiml,
    handle_conversation_relay,
)
from app.voice.security import is_valid_twilio_signature

router = APIRouter(tags=["voice"])


def _external_webhook_url(request: Request, settings: Settings) -> str:
    """Build the externally configured URL used by Twilio signature validation."""

    if settings.twilio_voice_public_url:
        base = settings.twilio_voice_public_url.rstrip("/")
        query = f"?{request.url.query}" if request.url.query else ""
        return f"{base}{request.url.path}{query}"
    return str(request.url)


@router.post("/voice", response_class=Response)
async def inbound_voice(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> Response:
    """Return ConversationRelay TwiML for an inbound hotel call."""

    if not settings.twilio_voice_public_url:
        raise HTTPException(
            status_code=503,
            detail="Voice endpoint is not configured with a public HTTPS URL.",
        )

    form = await request.form()
    parameters = {key: str(value) for key, value in form.items()}

    if settings.twilio_webhook_validate:
        if not settings.twilio_auth_token:
            raise HTTPException(
                status_code=503,
                detail="Twilio webhook validation is enabled but no auth token is configured.",
            )
        signature = request.headers.get("x-twilio-signature", "")
        valid = is_valid_twilio_signature(
            settings.twilio_auth_token,
            _external_webhook_url(request, settings),
            parameters,
            signature,
        )
        if not valid:
            raise HTTPException(status_code=403, detail="Invalid Twilio signature.")

    try:
        twiml = build_conversation_relay_twiml(settings.twilio_voice_public_url)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return Response(content=twiml, media_type="text/xml")


@router.websocket("/ws/voice")
async def conversation_relay_socket(
    websocket: WebSocket,
    settings: Settings = Depends(get_settings),
) -> None:
    """Accept a signed Twilio ConversationRelay WebSocket session."""
    if settings.twilio_webhook_validate:
        if not settings.twilio_auth_token:
            await websocket.close(code=1011, reason="Voice validation is not configured.")
            return

        signature = websocket.headers.get("x-twilio-signature", "")
        parsed_url = urlsplit(str(websocket.url))
        parameters = dict(parse_qsl(parsed_url.query, keep_blank_values=True))
        if not is_valid_twilio_signature(
            settings.twilio_auth_token,
            str(websocket.url),
            parameters,
            signature,
        ):
            await websocket.close(code=1008, reason="Invalid Twilio signature.")
            return

    persistence = getattr(websocket.app.state, "persistence", None)
    try:
        await handle_conversation_relay(websocket, settings, persistence)
    except WebSocketDisconnect:
        return
