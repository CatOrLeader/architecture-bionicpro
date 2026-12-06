CREATE ROLE scheduler LOGIN PASSWORD 'bionic_scheduler_local';
CREATE DATABASE airflow_meta OWNER scheduler;
CREATE DATABASE crm;
CREATE DATABASE telemetry;
CREATE ROLE reports_source LOGIN PASSWORD 'bionic_source_local';

\connect crm
CREATE EXTENSION btree_gist;
CREATE TABLE device_assignments (
    device_id text NOT NULL CHECK (device_id <> ''),
    owner_sub uuid NOT NULL,
    assigned_at timestamptz NOT NULL,
    returned_at timestamptz CHECK (assigned_at < returned_at),
    EXCLUDE USING gist (device_id WITH =, tstzrange(assigned_at, returned_at, '[)') WITH &&)
);
INSERT INTO device_assignments (device_id, owner_sub, assigned_at) VALUES
    ('BP-101', '11111111-1111-4111-8111-111111111111', CURRENT_DATE - 7),
    ('BP-102', '11111111-1111-4111-8111-111111111111', CURRENT_DATE - 7),
    ('BP-201', '22222222-2222-4222-8222-222222222222', CURRENT_DATE - 7);
GRANT SELECT ON device_assignments TO reports_source;

\connect telemetry
CREATE TABLE movements (
    event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    device_id text NOT NULL,
    event_at timestamptz NOT NULL,
    response_ms integer NOT NULL CHECK (response_ms >= 0)
);
CREATE INDEX ON movements (event_at);
INSERT INTO movements (device_id, event_at, response_ms) VALUES
    ('BP-101', CURRENT_DATE - interval '16 hours', 74),
    ('BP-101', CURRENT_DATE - interval '15 hours', 82),
    ('BP-102', CURRENT_DATE - interval '14 hours', 91),
    ('BP-201', CURRENT_DATE - interval '13 hours', 76);
GRANT SELECT ON movements TO reports_source;
