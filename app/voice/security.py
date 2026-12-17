from collections.abc import Mapping

from twilio.request_validator import RequestValidator


def is_valid_twilio_signature(
    auth_token: str,
    url: str,
    parameters: Mapping[str, str],
    signature: str,
) -> bool:
    """Validate a Twilio-signed HTTP or WebSocket request using the official SDK."""

    validator = RequestValidator(auth_token)
    return validator.validate(url, parameters, signature)
