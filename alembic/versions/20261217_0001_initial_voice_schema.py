"""Create the initial Guest2Book Voice AI persistence schema.

Revision ID: 20261217_0001
Revises:
"""

from alembic import op

revision = "20261217_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS voice")

    op.execute(
        """
        CREATE TABLE voice.properties (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            slug text NOT NULL UNIQUE,
            display_name text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        INSERT INTO voice.properties (slug, display_name)
        VALUES ('k-hotels', 'K Hotels')
        ON CONFLICT (slug) DO UPDATE SET display_name = EXCLUDED.display_name
        """
    )
    op.execute(
        """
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
        )
        """
    )
    op.execute(
        """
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
        )
        """
    )
    op.execute(
        """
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
        )
        """
    )
    op.execute(
        "CREATE INDEX calls_property_started_idx "
        "ON voice.calls (property_id, started_at DESC)"
    )
    op.execute(
        "CREATE INDEX enquiries_property_status_created_idx "
        "ON voice.enquiries (property_id, status, created_at DESC)"
    )
    op.execute(
        "CREATE INDEX handoffs_property_status_created_idx "
        "ON voice.handoff_cases (property_id, status, created_at DESC)"
    )


def downgrade() -> None:
    op.execute("DROP SCHEMA IF EXISTS voice CASCADE")
