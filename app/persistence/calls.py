import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.schemas.enquiry import EnquiryExtraction
from app.schemas.handoff import HandoffCase


class CallPersistenceRepository:
    """Persist validated call outcomes through SQLAlchemy sessions.

    Full transcripts are deliberately not stored. Only call metadata, validated
    enquiry fields and staff handoff summaries are retained.
    """

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    async def start_call(self, call_sid: str, property_slug: str) -> UUID:
        """Create a call row once; retries for the same property are idempotent."""

        statement = text(
            """
            INSERT INTO voice.calls (call_sid, property_id)
            SELECT :call_sid, id
            FROM voice.properties
            WHERE slug = :property_slug
            ON CONFLICT (call_sid) DO UPDATE
                SET call_sid = EXCLUDED.call_sid
                WHERE voice.calls.property_id = EXCLUDED.property_id
            RETURNING id
            """
        )
        async with self._sessions() as session:
            async with session.begin():
                result = await session.execute(
                    statement,
                    {"call_sid": call_sid, "property_slug": property_slug},
                )
                call_id = result.scalar_one_or_none()

        if call_id is None:
            raise LookupError(
                f"Unknown property slug or call SID belongs to another property: {property_slug}"
            )
        return call_id

    async def complete_call(
        self,
        call_sid: str,
        extraction: EnquiryExtraction | None = None,
        handoff: HandoffCase | None = None,
    ) -> UUID | None:
        """Finalize a call and atomically upsert its enquiry and optional handoff."""

        async with self._sessions() as session:
            async with session.begin():
                call_result = await session.execute(
                    text(
                        """
                        SELECT id, property_id
                        FROM voice.calls
                        WHERE call_sid = :call_sid
                        FOR UPDATE
                        """
                    ),
                    {"call_sid": call_sid},
                )
                call = call_result.mappings().first()
                if call is None:
                    raise LookupError(f"Call {call_sid} was not registered at setup.")

                if extraction is None:
                    await session.execute(
                        text(
                            """
                            UPDATE voice.calls
                            SET status = 'completed',
                                ended_at = COALESCE(ended_at, now()),
                                updated_at = now()
                            WHERE id = :call_id
                            """
                        ),
                        {"call_id": call["id"]},
                    )
                    return None

                summary = handoff.summary if handoff else _build_summary(extraction)
                extraction_json = json.dumps(extraction.model_dump(mode="json"))
                await session.execute(
                    text(
                        """
                        UPDATE voice.calls
                        SET status = 'completed',
                            ended_at = COALESCE(ended_at, now()),
                            extraction = CAST(:extraction AS jsonb),
                            summary = :summary,
                            updated_at = now()
                        WHERE id = :call_id
                        """
                    ),
                    {
                        "call_id": call["id"],
                        "extraction": extraction_json,
                        "summary": summary,
                    },
                )

                enquiry_status = (
                    "reservation_requested"
                    if extraction.outcome == "reservation_request"
                    else "new"
                )
                enquiry_result = await session.execute(
                    text(
                        """
                        INSERT INTO voice.enquiries (
                            property_id, call_id, guest_full_name, guest_phone, guest_email,
                            intent, check_in, check_out, adults, children, rooms,
                            room_preferences, service_interest, special_requests,
                            missing_information, confidence, outcome, status
                        )
                        VALUES (
                            :property_id, :call_id, :guest_full_name, :guest_phone, :guest_email,
                            :intent, :check_in, :check_out, :adults, :children, :rooms,
                            CAST(:room_preferences AS jsonb), :service_interest,
                            CAST(:special_requests AS jsonb), CAST(:missing_information AS jsonb),
                            :confidence, :outcome, :status
                        )
                        ON CONFLICT (call_id) DO UPDATE SET
                            guest_full_name = EXCLUDED.guest_full_name,
                            guest_phone = EXCLUDED.guest_phone,
                            guest_email = EXCLUDED.guest_email,
                            intent = EXCLUDED.intent,
                            check_in = EXCLUDED.check_in,
                            check_out = EXCLUDED.check_out,
                            adults = EXCLUDED.adults,
                            children = EXCLUDED.children,
                            rooms = EXCLUDED.rooms,
                            room_preferences = EXCLUDED.room_preferences,
                            service_interest = EXCLUDED.service_interest,
                            special_requests = EXCLUDED.special_requests,
                            missing_information = EXCLUDED.missing_information,
                            confidence = EXCLUDED.confidence,
                            outcome = EXCLUDED.outcome,
                            status = CASE
                                WHEN voice.enquiries.status IN (\n                                    'confirmed', 'declined', 'cancelled'\n                                )
                                    THEN voice.enquiries.status
                                ELSE EXCLUDED.status
                            END,
                            updated_at = now()
                        RETURNING id
                        """
                    ),
                    {
                        "property_id": call["property_id"],
                        "call_id": call["id"],
                        "guest_full_name": extraction.guest.full_name,
                        "guest_phone": extraction.guest.phone,
                        "guest_email": (\n                            str(extraction.guest.email) if extraction.guest.email else None\n                        ),
                        "intent": extraction.intent.value,
                        "check_in": extraction.stay.check_in,
                        "check_out": extraction.stay.check_out,
                        "adults": extraction.stay.adults,
                        "children": extraction.stay.children,
                        "rooms": extraction.stay.rooms,
                        "room_preferences": json.dumps(extraction.stay.room_preferences),
                        "service_interest": extraction.service_interest,
                        "special_requests": json.dumps(extraction.special_requests),
                        "missing_information": json.dumps(extraction.missing_information),
                        "confidence": extraction.confidence,
                        "outcome": extraction.outcome,
                        "status": enquiry_status,
                    },
                )
                enquiry_id = enquiry_result.scalar_one()

                if handoff is not None:
                    await session.execute(
                        text(
                            """
                            INSERT INTO voice.handoff_cases (
                                property_id, call_id, enquiry_id, reason, summary,
                                payload, status
                            )
                            VALUES (
                                :property_id, :call_id, :enquiry_id, :reason, :summary,
                                CAST(:payload AS jsonb), 'prepared'
                            )
                            ON CONFLICT (call_id) DO NOTHING
                            """
                        ),
                        {
                            "property_id": call["property_id"],
                            "call_id": call["id"],
                            "enquiry_id": enquiry_id,
                            "reason": handoff.reason,
                            "summary": handoff.summary,
                            "payload": json.dumps(handoff.model_dump(mode="json")),
                        },
                    )

                return enquiry_id


def _build_summary(extraction: EnquiryExtraction) -> str:
    """Build a compact staff summary without inventing missing details."""

    parts = [f"Guest intent: {extraction.intent.value}."]
    if extraction.stay.check_in:
        parts.append(f"Check-in: {extraction.stay.check_in.isoformat()}.")
    if extraction.stay.check_out:
        parts.append(f"Check-out: {extraction.stay.check_out.isoformat()}.")
    if extraction.stay.adults is not None:
        parts.append(f"Adults: {extraction.stay.adults}.")
    if extraction.stay.children is not None:
        parts.append(f"Children: {extraction.stay.children}.")
    if extraction.stay.rooms is not None:
        parts.append(f"Rooms requested: {extraction.stay.rooms}.")
    if extraction.service_interest:
        parts.append(f"Service: {extraction.service_interest}.")
    if extraction.missing_information:
        parts.append(f"Still needed: {', '.join(extraction.missing_information)}.")
    return " ".join(parts)
