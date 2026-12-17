-- Private, server-only persistence for Guest2Book Voice AI.
-- This schema is not intended for anonymous or authenticated Data API access.

CREATE SCHEMA IF NOT EXISTS voice;

REVOKE ALL ON SCHEMA voice FROM PUBLIC, anon, authenticated;

CREATE TABLE voice.properties (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    slug text NOT NULL UNIQUE,
    display_name text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO voice.properties (slug, display_name)
VALUES ('k-hotels', 'K Hotels')
ON CONFLICT (slug) DO UPDATE
SET display_name = EXCLUDED.display_name;

CREATE TABLE voice.calls (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id uuid NOT NULL REFERENCES voice.properties(id),
    call_sid text NOT NULL UNIQUE,
    status text NOT NULL DEFAULT 'in_progress'
        CHECK (status IN ('in_progress', 'completed', 'failed')),
    started_at timestamptz NOT NULL DEFAULT now(),
    ended_at timestamptz,
    extraction jsonb,
    summary text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (ended_at IS NULL OR ended_at >= started_at)
);

CREATE TABLE voice.enquiries (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id uuid NOT NULL REFERENCES voice.properties(id),
    call_id uuid NOT NULL UNIQUE REFERENCES voice.calls(id) ON DELETE CASCADE,
    guest_full_name text,
    guest_phone text,
    guest_email text,
    intent text NOT NULL
        CHECK (intent IN ('accommodation', 'dining', 'spa', 'event', 'general', 'unknown')),
    check_in date,
    check_out date,
    adults integer CHECK (adults IS NULL OR adults BETWEEN 1 AND 30),
    children integer CHECK (children IS NULL OR children BETWEEN 0 AND 30),
    rooms integer CHECK (rooms IS NULL OR rooms BETWEEN 1 AND 20),
    room_preferences jsonb NOT NULL DEFAULT '[]'::jsonb,
    service_interest text,
    special_requests jsonb NOT NULL DEFAULT '[]'::jsonb,
    missing_information jsonb NOT NULL DEFAULT '[]'::jsonb,
    confidence numeric(4,3) NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    outcome text NOT NULL CHECK (outcome IN ('enquiry', 'reservation_request')),
    status text NOT NULL DEFAULT 'new'
        CHECK (status IN (
            'new', 'qualified', 'reservation_requested',
            'awaiting_staff_confirmation', 'confirmed', 'declined', 'cancelled'
        )),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (check_in IS NULL OR check_out IS NULL OR check_out > check_in)
);

CREATE TABLE voice.handoff_cases (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id uuid NOT NULL REFERENCES voice.properties(id),
    call_id uuid NOT NULL UNIQUE REFERENCES voice.calls(id) ON DELETE CASCADE,
    enquiry_id uuid NOT NULL REFERENCES voice.enquiries(id) ON DELETE CASCADE,
    reason text NOT NULL,
    summary text NOT NULL,
    payload jsonb NOT NULL,
    priority text NOT NULL DEFAULT 'normal'
        CHECK (priority IN ('normal', 'high', 'urgent')),
    status text NOT NULL DEFAULT 'prepared'
        CHECK (status IN ('prepared', 'pending', 'assigned', 'resolved', 'cancelled')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX calls_property_started_idx
    ON voice.calls (property_id, started_at DESC);
CREATE INDEX enquiries_property_status_created_idx
    ON voice.enquiries (property_id, status, created_at DESC);
CREATE INDEX handoffs_property_status_created_idx
    ON voice.handoff_cases (property_id, status, created_at DESC);

ALTER TABLE voice.properties ENABLE ROW LEVEL SECURITY;
ALTER TABLE voice.calls ENABLE ROW LEVEL SECURITY;
ALTER TABLE voice.enquiries ENABLE ROW LEVEL SECURITY;
ALTER TABLE voice.handoff_cases ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON ALL TABLES IN SCHEMA voice FROM PUBLIC, anon, authenticated;
GRANT USAGE ON SCHEMA voice TO service_role;
GRANT ALL ON ALL TABLES IN SCHEMA voice TO service_role;

ALTER DEFAULT PRIVILEGES IN SCHEMA voice
    REVOKE ALL ON TABLES FROM PUBLIC, anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA voice
    GRANT ALL ON TABLES TO service_role;
