import json

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import app
from app.voice.conversation_relay import build_conversation_relay_twiml


def test_build_conversation_relay_twiml_uses_secure_websocket_url() -> None:
    twiml = build_conversation_relay_twiml("https://voice.example.test")
    assert 'url="wss://voice.example.test/ws/voice"' in twiml
    assert "en-US" in twiml
    assert "virtual assistant" in twiml


def test_build_conversation_relay_twiml_rejects_non_https_url() -> None:
    try:
        build_conversation_relay_twiml("http://voice.example.test")
    except ValueError as exc:
        assert "HTTPS" in str(exc)
    else:
        raise AssertionError("Expected an insecure public URL to be rejected")


def test_inbound_voice_returns_conversation_relay_twiml() -> None:
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_env="test",
        twilio_voice_public_url="https://voice.example.test",
        twilio_webhook_validate=False,
    )
    try:
        with TestClient(app) as client:
            response = client.post("/voice", data={"CallSid": "CA-test"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/xml")
    assert "wss://voice.example.test/ws/voice" in response.text


def test_conversation_relay_socket_returns_fallback_without_groq_key() -> None:
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_env="test",
        twilio_webhook_validate=False,
        voice_max_history_messages=12,
    )
    try:
        with TestClient(app) as client:
            with client.websocket_connect("/ws/voice") as websocket:
                websocket.send_text(json.dumps({"type": "setup", "callSid": "CA-test"}))
                websocket.send_text(
                    json.dumps({"type": "prompt", "voicePrompt": "Do you have rooms?"})
                )
                response = websocket.receive_json()
    finally:
        app.dependency_overrides.clear()

    assert response["type"] == "text"
    assert response["last"] is True
    assert "trouble responding" in response["token"]
