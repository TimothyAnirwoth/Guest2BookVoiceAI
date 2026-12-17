# Guest2Book Voice AI

A voice-first hospitality conversion assistant that helps hotel guests make enquiries, understand verified hotel offerings, and submit qualified reservation requests over a natural phone conversation.

**Initial deployment target:** K Hotels  
**Initial language:** English  
**Operating model:** Hybrid — AI handles enquiries and qualification; hotel staff confirm reservations.  
**Integration strategy:** Standalone application initially, with clean API boundaries for future Guest2Book integration.

> This is not a generic FAQ chatbot or a replacement booking engine. Its purpose is to turn voice enquiries into structured, actionable hotel opportunities while preserving human authority over consequential booking decisions.

## What it should do

- Answer hotel questions using approved, property-specific knowledge.
- Understand the guest's intent and ask only useful follow-up questions.
- Capture structured enquiry details such as dates, party size, room preferences, contact details and special requirements.
- Distinguish an enquiry, a reservation request and a confirmed booking.
- Prepare a concise handoff for hotel staff when confirmation or intervention is required.
- Produce useful post-call outcomes and operational metrics.

## Safety and trust rules

- Never invent room availability, rates, policies, facilities or booking confirmations.
- Use only verified hotel knowledge and authorised system responses.
- Do not claim a reservation is confirmed unless an authorised hotel system or staff member confirms it.
- Escalate uncertainty, sensitive requests, complaints and explicit requests for a human.
- Keep guest data scoped to the relevant call and property; do not expose one guest's information to another.

## Initial architecture

Twilio Voice and ConversationRelay connect callers to a Python FastAPI service. A conversational agent built around LangGraph and Groq handles reasoning and invokes narrowly scoped hospitality tools. Neon PostgreSQL stores call metadata, structured enquiries and handoff outcomes; SQLAlchemy manages database access and Alembic manages schema migrations. Human handoff is an explicit workflow outcome, not an afterthought.

The Twilio integration will be isolated behind an adapter. We will run a small technical spike comparing Twilio Agent Connect (ConversationRelay-only mode) with a direct ConversationRelay WebSocket integration before committing to one implementation path.

See [docs/architecture.md](docs/architecture.md) for boundaries and decisions.

## Development status

Implemented on the current feature branch:

- FastAPI inbound voice endpoint and ConversationRelay WebSocket adapter.
- Groq streaming conversation service with bounded per-call history and interruption cancellation.
- Initial deterministic retrieval over a small set of approved K Hotels facts.
- Validated post-call enquiry extraction and staff handoff preparation.
- Transactional PostgreSQL persistence for calls, enquiries and handoff cases, using SQLAlchemy and Alembic.
- Dedicated Neon PostgreSQL 17 project provisioned in Frankfurt; initial `voice` schema and Alembic version marker applied and verified.
- A schema-scoped `guest2bookvoiceai_app` runtime role created and its database permissions verified.
- Automated unit tests and GitHub Actions lint/test checks.

Not yet complete: local SQLAlchemy connection verification, secure deployment environment configuration, delivery of handoff cases to staff, live availability/PMS integration, and a real Twilio phone test. The current knowledge retriever is lexical rather than semantic; it must not be treated as a complete hotel knowledge base.

## Local setup

Requirements: Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```powershell
uv sync
Copy-Item .env.example .env
# Set DATABASE_URL in .env before applying migrations.
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

Do not commit `.env` or real credentials. See `.env.example` for variable names.

## Planned milestones

1. **Voice connection spike:** inbound Twilio call, ConversationRelay WebSocket, concise spoken response.
2. **Reliable conversation loop:** session state, interruptions, timeouts, graceful recovery and tests.
3. **Verified hotel knowledge:** grounded answers with explicit uncertainty.
4. **Enquiry qualification:** structured lead extraction and validation.
5. **Human handoff:** staff-ready summary and clear reservation status.
6. **Post-call intelligence:** outcome records, evaluation and demo analytics.

## License

MIT. See [LICENSE](LICENSE).
