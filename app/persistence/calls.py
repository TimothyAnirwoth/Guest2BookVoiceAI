import json
from typing import Any
from uuid import UUID

from app.schemas.enquiry import EnquiryExtraction
from app.schemas.handoff import HandoffCase


class CallPersistenceRepository:
    """Persist call outcomes through a server-side PostgreSQL connection.

    Full transcripts are deliberately not stored. Only call metadata, validated
    enquiry fields and staff handoff summaries are retained.
    """

    def __init__(self, pool: Any) -> None:
        self._pool = pool

    async def start_call(self, call_sid: str, property_slug: str) -> UUID:
        """Create a call row once; retries for the same property are idempotent."""

        async with self._pool.acquire() as connection:
            call_id = await connection.fetchval(
                """
                INSERT INTO voice.calls (call_sid, property_id)
                SELECT $1, id
                FROM voice.properties
                WHERE slug = $2
                ON CONFLICT (call_sid) DO UPDATE
                    SET call_sid = EXCLUDED.call_sid
                    WHERE voice.calls.property_id = EXCLUDED.property_id
                RETURNING id
                """,
                call_sid,
                property_slug,
            )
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

        async with self._pool.acquire() as connection:
            async with connection.transaction():
                call = await connection.fetchrow(
                    """
                    SELECT id, property_id
                    FROM voice.calls
                    WHERE call_sid = $1
                    FOR UPDATE
                    """,
                    call_sid,
                )
                if call is None:
                    raise LookupError(f"Call {call_sid} was not registered at setup.")

                if extraction is None:
                    await connection.execute(
                        """
                        UPDATE voice.calls
                        SET status = 'completed',
                            ended_at = COALESCE(ended_at, now()),
                            updated_at = now()
                        WHERE id = $1
                        """,
                        call["id"],
                    )
                    return None

                summary = handoff.summary if handoff else _build_summary(extraction)
                extraction_json = json.dumps(extraction.model_dump(mode="json"))
                await connection.execute(
                    """
                    UPDATE voice.calls
                    SET status = 'completed',
                        ended_at = COALESCE(ended_at, now()),
                        extraction = $2::jsonb,
                        summary = $3,
                        updated_at = now()
                    WHERE id = $1
                    """,
                    call["id"],
                    extraction_json,
                    summary,
                )

                enquiry_status = (
                    "reservation_requested"
                    if extraction.outcome == "reservation_request"
                    else "new"
                )
                enquiry = await connection.fetchrow(
                    """
                    INSERT INTO voice.enquiries (
                        property_id, call_id, guest_full_name, guest_phone, guest_email,
                        intent, check_in, check_out, adults, children, rooms,
                        room_preferences, service_interest, special_requests,
                        missing_information, confidence, outcome, status
                    )
                    VALUES (
                        $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11,
                        $12::jsonb, $13, $14::jsonb, $15::jsonb, $16, $17, $18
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
                            WHEN voice.enquiries.status IN ('confirmed', 'declined', 'cancelled')
                                THEN voice.enquiries.status
                            ELSE EXCLUDED.status
                        END,
                        updated_at = now()
                    RETURNING id
                    """,
                    call["property_id"],
                    call["id"],
                    extraction.guest.full_name,
                    extraction.guest.phone,
                    str(extraction.guest.email) if extraction.guest.email else None,
                    extraction.intent.value,
                    extraction.stay.check_in,
                    extraction.stay.check_out,
                    extraction.stay.adults,
                    extraction.stay.children,
                    extraction.stay.rooms,
                    json.dumps(extraction.stay.room_preferences),
                    extraction.service_interest,
                    json.dumps(extraction.special_requests),
                    json.dumps(extraction.missing_information),
                    extraction.confidence,
                    extraction.outcome,
                    enquiry_status,
                )
                enquiry_id = enquiry["id"]

                if handoff is not None:
                    await connection.execute(
                        """
                        INSERT INTO voice.handoff_cases (
                            property_id, call_id, enquiry_id, reason, summary,
                            payload, status
                        )
                        VALUES ($1, $2, $3, $4, $5, $6::jsonb, 'prepared')
                        ON CONFLICT (call_id) DO NOTHING
                        """,
                        call["property_id"],
                        call["id"],
                        enquiry_id,
                        handoff.reason,
                        handoff.summary,
                        json.dumps(handoff.model_dump(mode="json")),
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
