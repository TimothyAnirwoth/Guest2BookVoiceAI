# Guest2Book Voice AI — Architecture

## 1. Product decisions

| Decision | Initial choice | Consequence |
|---|---|---|
| Product integration | Independent | Runs without the existing Guest2Book web app or Agent Platform. |
| Language | English | English STT/TTS and prompts first; language is a configurable capability, not a hard-coded assumption. |
| Autonomy | Hybrid | AI may answer, qualify and prepare requests. Staff confirm reservations and other consequential actions. |
| Product shape | Modular monolith | One deployable Python service with explicit internal boundaries. |
| Voice channel | Twilio Voice + ConversationRelay | Managed speech recognition/synthesis; no raw-audio pipeline in the first release. |
| Agent runtime | LangGraph + Groq | Keep hospitality logic and tool permissions under application control. |
| Persistence | Neon PostgreSQL + SQLAlchemy + Alembic | Calls, enquiry records and handoff outcomes; provider-managed PostgreSQL with application-owned schema and access logic. |

## 2. Runtime flow

1. A guest calls the hotel's Twilio number.
2. Twilio routes the call to the application's voice entry endpoint and establishes a ConversationRelay WebSocket.
3. The voice adapter validates the connection and creates an isolated call session.
4. Caller utterances are passed to the conversation service.
5. LangGraph invokes the model and, where needed, narrowly scoped tools:
   - verified hotel knowledge search;
   - enquiry detail extraction and validation;
   - creation of a reservation request / qualified lead;
   - human handoff preparation.
6. The response is returned to ConversationRelay for speech.
7. On call completion, the service persists a structured outcome and summary.

## 3. Logical components

- **Voice adapter:** Twilio webhook/TwiML and ConversationRelay WebSocket protocol. It must not contain hotel business rules.
- **Session service:** call lifecycle, per-call state, turn history, idempotency and cleanup.
- **Conversation service:** short, voice-appropriate turns; calls the LangGraph workflow.
- **Agent workflow:** intent understanding, missing-information detection, verified retrieval, tool selection and response generation.
- **Knowledge service:** retrieves only approved, property-scoped facts. Unknown or low-confidence facts produce clarification or handoff, never invention.
- **Enquiry service:** validates and stores structured guest requirements. It cannot mark a request as confirmed.
- **Handoff service:** creates a staff-ready case with caller details, intent, collected requirements, unresolved questions and escalation reason.
- **Persistence layer:** SQLAlchemy async sessions and repositories for calls, enquiries and handoff events.
- **Observability/evaluation:** structured logs, timing, error categories and testable conversation outcomes. Avoid logging secrets or unnecessary personal data.

## 4. Hybrid autonomy contract

### AI may
- Answer questions supported by approved hotel knowledge.
- Ask for missing details and summarise guest requirements.
- Create or update an enquiry / reservation request.
- Explain that staff will verify availability, rates or other details.
- Escalate when confidence is insufficient, the guest asks for a person, or the request is outside the authorised scope.

### AI may not
- Invent availability, prices, promotions, policies or room categories.
- Claim that a room is held or a reservation is confirmed without authoritative confirmation.
- Take payment details or perform financial transactions.
- Override hotel policy or bypass staff approval.

Use explicit statuses: `enquiry`, `qualified`, `reservation_requested`, `awaiting_staff_confirmation`, `confirmed`, `declined`, `cancelled`. Only an authorised staff/system action may transition a request to `confirmed`.

## 5. Data boundaries

Initial entities:
- **Call:** Twilio Call SID, timestamps, status, language, outcome and technical metadata.
- **Conversation turn:** call-scoped speaker, text, sequence and timestamps, subject to retention policy.
- **Enquiry:** guest contact details (when supplied), stay/event intent, dates, party size, preferences, missing details and status.
- **Knowledge document/chunk:** property identifier, source, verification status, effective dates and content.
- **Handoff:** enquiry/call reference, reason, summary, priority and staff outcome.

Every hotel record must be scoped by property. Guest-provided statements are untrusted input, not policy or knowledge. Keep secrets in environment variables. Validate Twilio webhook signatures on HTTP webhooks and secure the WebSocket handshake according to Twilio's current protocol guidance.

## 6. Integration boundaries

This application is independent at launch. Do not import code from Guest2BookAI or Guest2BookAgentPlatform. Expose versioned internal APIs and stable enquiry/handoff schemas so a future CRM integration can be added without moving voice or agent logic into those systems.

## 7. Twilio integration decision

**Preferred first experiment:** Twilio Agent Connect Python SDK in ConversationRelay-only mode, because it may reduce protocol plumbing while allowing our own callback to invoke the LangGraph/Groq agent.

**Comparison path:** direct ConversationRelay WebSocket integration where we own protocol handling and event lifecycle.

Before choosing, validate:
- support for our required ConversationRelay events and call lifecycle;
- interruption / barge-in behaviour and response cancellation;
- streaming response support and perceived latency;
- error handling and clean human handoff;
- testability and compatibility with the current FastAPI/LangGraph service.

Keep this choice behind `app/voice/` so the rest of the application is not coupled to the SDK. Do not add Conversation Memory, Conversation Intelligence, TaskRouter or extra channels until a demonstrated requirement justifies them. A simple, reliable staff handoff is sufficient for the first version.

## 8. Initial repository layout

```text
app/
  api/             # health and Twilio HTTP endpoints
  voice/            # Twilio adapter and WebSocket protocol
  sessions/         # call-scoped state and lifecycle
  agent/            # LangGraph workflow and prompts
  knowledge/        # verified retrieval
  enquiries/        # qualification and request lifecycle
  handoff/          # staff escalation contract
  persistence/      # SQLAlchemy repositories
  core/             # settings, logging, shared types
tests/
  unit/
  integration/
  evaluation/
docs/
  architecture.md
  decisions/
```

## 9. First implementation milestone

Prove one complete vertical slice before adding advanced features:

**Inbound call → Twilio ConversationRelay → FastAPI WebSocket → short English response → graceful call end.**

Acceptance criteria:
- a real test call reaches the backend;
- session/call identifiers are correlated in logs;
- no secrets or unnecessary guest data are logged;
- malformed events and disconnects do not crash the service;
- tests cover protocol parsing and session cleanup;
- measured first-response latency is recorded.

Only after this works should we add hotel knowledge and lead capture.


## 10. Current implementation state

The current feature branch implements the first backend slices, with these explicit boundaries:

- The FastAPI voice route returns TwiML for a secure ConversationRelay WebSocket.
- The WebSocket adapter streams Groq responses, keeps bounded call-local turn history and cancels an active response when a caller interrupts.
- A deterministic lexical retriever exposes only the initial K Hotels project-approved facts: reservations contact details, website, dining overview and Linora Spa. It is not semantic RAG and does not contain room rates, live availability, policies, menus or opening hours.
- Groq performs one structured enquiry extraction after the call session ends. The result is validated against the enquiry schema; the AI outcome is limited to `enquiry` or `reservation_request`.
- When required, a staff handoff payload is prepared from the extracted details.
- When a dedicated database is configured, the call is registered at session setup and its validated extraction, enquiry and optional handoff are persisted in one transaction at disconnect.
- Full transcripts and raw caller-ID numbers are not retained by the persistence layer.

The following are intentionally not complete yet:

1. Provisioning the dedicated Neon database and applying the initial Alembic migration.
2. Staff notification or an actual Twilio transfer workflow.
3. Authoritative live availability/rate lookup and PMS handoff.
4. Real phone-call validation with Twilio credentials and a public HTTPS deployment.
5. Semantic retrieval, source-document ingestion and hotel-side knowledge approval tooling.

Do not describe a request as booked or handed to a staff member until a real authorised system action confirms that transition.


## 11. Persistence implementation

The application uses a server-side SQLAlchemy async engine connected to a dedicated Neon PostgreSQL database. A bounded connection pool and async session factory are owned by the FastAPI lifespan; the private `voice` schema stores calls, enquiries and handoff cases. Alembic owns versioned schema migrations.

The first persistence slice deliberately does not retain full conversation transcripts or caller-ID numbers. Guest contact details are stored only when extracted from information the caller voluntarily provides. Call outcome and handoff writes run in one database transaction. A call SID and one-enquiry-per-call constraint make retries idempotent, and duplicate extraction cannot overwrite terminal staff outcomes.

The database URL is a server-only secret. Use the connection type recommended by Neon for a persistent FastAPI service, and keep the database credentials out of source control. The `voice` schema is not exposed through a public API. Before production, use a dedicated least-privilege database role for the application rather than the Neon project owner credentials.

The initial migration is committed under `alembic/versions/` and must be applied only to the dedicated Voice AI Neon database. Set `DATABASE_URL` locally and in the deployment environment; never commit credentials.
