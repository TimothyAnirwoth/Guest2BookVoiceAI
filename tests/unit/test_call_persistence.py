from contextlib import asynccontextmanager
from uuid import uuid4

import pytest

from app.persistence.calls import CallPersistenceRepository
from app.schemas.enquiry import EnquiryExtraction, EnquiryIntent
from app.schemas.handoff import HandoffCase


class FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FakeConnection:
    def transaction(self):
        return FakeTransaction()

    def __init__(self):
        self.call_id = uuid4()
        self.property_id = uuid4()
        self.enquiry_id = uuid4()
        self.fetchval_calls = []
        self.fetchrow_calls = []
        self.execute_calls = []

    async def fetchval(self, query, *args):
        self.fetchval_calls.append((query, args))
        return self.call_id

    async def fetchrow(self, query, *args):
        self.fetchrow_calls.append((query, args))
        if "SELECT id, property_id" in query:
            return {"id": self.call_id, "property_id": self.property_id}
        if "INSERT INTO voice.enquiries" in query:
            return {"id": self.enquiry_id}
        raise AssertionError(f"Unexpected fetchrow query: {query}")

    async def execute(self, query, *args):
        self.execute_calls.append((query, args))
        return "UPDATE 1"


class FakePool:
    def __init__(self):
        self.connection = FakeConnection()

    @asynccontextmanager
    async def acquire(self):
        yield self.connection


@pytest.mark.asyncio
async def test_start_call_is_property_scoped_and_returns_call_id():
    pool = FakePool()
    repository = CallPersistenceRepository(pool)

    result = await repository.start_call("CA-test", "k-hotels")

    assert result == pool.connection.call_id
    query, args = pool.connection.fetchval_calls[0]
    assert "voice.properties" in query
    assert "ON CONFLICT (call_sid)" in query
    assert args == ("CA-test", "k-hotels")


@pytest.mark.asyncio
async def test_complete_call_persists_enquiry_and_optional_handoff_atomically():
    pool = FakePool()
    repository = CallPersistenceRepository(pool)
    extraction = EnquiryExtraction(
        intent=EnquiryIntent.ACCOMMODATION,
        handoff_required=True,
        handoff_reason="Staff must verify availability.",
        outcome="reservation_request",
    )
    handoff = HandoffCase(
        intent=EnquiryIntent.ACCOMMODATION,
        reason="Staff must verify availability.",
        summary="Guest requests a stay; staff must verify availability.",
        guest=extraction.guest,
        stay=extraction.stay,
    )

    result = await repository.complete_call("CA-test", extraction, handoff)

    assert result == pool.connection.enquiry_id
    assert len(pool.connection.fetchrow_calls) == 2
    enquiry_query, enquiry_args = pool.connection.fetchrow_calls[1]
    assert "INSERT INTO voice.enquiries" in enquiry_query
    assert enquiry_args[-2:] == ("reservation_request", "reservation_requested")
    assert any(
        "INSERT INTO voice.handoff_cases" in query
        for query, _ in pool.connection.execute_calls
    )


@pytest.mark.asyncio
async def test_complete_call_without_extraction_only_closes_call():
    pool = FakePool()
    repository = CallPersistenceRepository(pool)

    result = await repository.complete_call("CA-test")

    assert result is None
    assert len(pool.connection.fetchrow_calls) == 1
    assert len(pool.connection.execute_calls) == 1
    assert "status = 'completed'" in pool.connection.execute_calls[0][0]
