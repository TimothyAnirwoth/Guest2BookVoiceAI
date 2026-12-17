from uuid import uuid4

import pytest

from app.persistence.calls import CallPersistenceRepository
from app.schemas.enquiry import EnquiryExtraction, EnquiryIntent
from app.schemas.handoff import HandoffCase


class FakeResult:
    def __init__(self, *, scalar=None, mapping=None):
        self._scalar = scalar
        self._mapping = mapping

    def scalar_one_or_none(self):
        return self._scalar

    def scalar_one(self):
        return self._scalar

    def mappings(self):
        return self

    def first(self):
        return self._mapping


class FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FakeSession:
    def __init__(self):
        self.call_id = uuid4()
        self.property_id = uuid4()
        self.enquiry_id = uuid4()
        self.execute_calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    def begin(self):
        return FakeTransaction()

    async def execute(self, statement, params=None):
        query = str(statement)
        self.execute_calls.append((query, params or {}))
        if "INSERT INTO voice.calls" in query:
            return FakeResult(scalar=self.call_id)
        if "SELECT id, property_id" in query:
            return FakeResult(mapping={"id": self.call_id, "property_id": self.property_id})
        if "INSERT INTO voice.enquiries" in query:
            return FakeResult(scalar=self.enquiry_id)
        return FakeResult()


class FakeSessionFactory:
    def __init__(self):
        self.session = FakeSession()

    def __call__(self):
        return self.session


@pytest.mark.asyncio
async def test_start_call_is_property_scoped_and_returns_call_id():
    sessions = FakeSessionFactory()
    repository = CallPersistenceRepository(sessions)

    result = await repository.start_call("CA-test", "k-hotels")

    assert result == sessions.session.call_id
    query, params = sessions.session.execute_calls[0]
    assert "voice.properties" in query
    assert "ON CONFLICT (call_sid)" in query
    assert params == {"call_sid": "CA-test", "property_slug": "k-hotels"}


@pytest.mark.asyncio
async def test_complete_call_persists_enquiry_and_optional_handoff_atomically():
    sessions = FakeSessionFactory()
    repository = CallPersistenceRepository(sessions)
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

    assert result == sessions.session.enquiry_id
    queries = [query for query, _ in sessions.session.execute_calls]
    assert sum("SELECT id, property_id" in query for query in queries) == 1
    assert any("INSERT INTO voice.enquiries" in query for query in queries)
    assert any("INSERT INTO voice.handoff_cases" in query for query in queries)
    enquiry_params = next(
        params for query, params in sessions.session.execute_calls
        if "INSERT INTO voice.enquiries" in query
    )
    assert enquiry_params["outcome"] == "reservation_request"
    assert enquiry_params["status"] == "reservation_requested"


@pytest.mark.asyncio
async def test_complete_call_without_extraction_only_closes_call():
    sessions = FakeSessionFactory()
    repository = CallPersistenceRepository(sessions)

    result = await repository.complete_call("CA-test")

    assert result is None
    assert len(sessions.session.execute_calls) == 2
    assert "status = 'completed'" in sessions.session.execute_calls[1][0]
