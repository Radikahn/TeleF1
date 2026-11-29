-- Tables added on top of the Ergast schema: race sessions and high-frequency car telemetry.
-- Idempotent: safe to re-run against an existing database.

-- One row per timed session of a race weekend. Only races ('R') are loaded in this project.
CREATE TABLE IF NOT EXISTS session (
    session_id   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    raceid       integer     NOT NULL REFERENCES races (raceid),
    session_type varchar(3)  NOT NULL CHECK (session_type IN ('FP1', 'FP2', 'FP3', 'SQ', 'S', 'Q', 'R')),
    start_time   timestamptz NOT NULL,                       -- lights out, UTC
    source       varchar(16) NOT NULL CHECK (source IN ('synthetic', 'fastf1')),
    UNIQUE (raceid, session_type)
);

-- One row per car per sample (~3.7 Hz, every 270 ms). Append-only and written in time order,
-- like a live ingest. This is the large table (~8.9M rows for the 2023 season).
CREATE TABLE IF NOT EXISTS telemetry_sample (
    session_id   integer     NOT NULL REFERENCES session (session_id) ON DELETE CASCADE,
    driverid     integer     NOT NULL REFERENCES drivers (driverid),
    lap          smallint    NOT NULL CHECK (lap > 0),
    ts           timestamptz NOT NULL,                       -- wall-clock sample time, UTC
    session_time interval    NOT NULL,                       -- time since start_time
    speed        smallint    NOT NULL CHECK (speed BETWEEN 0 AND 400),      -- km/h
    rpm          smallint    NOT NULL CHECK (rpm BETWEEN 0 AND 20000),
    gear         smallint    NOT NULL CHECK (gear BETWEEN 0 AND 8),         -- 0 = neutral
    throttle     smallint    NOT NULL CHECK (throttle BETWEEN 0 AND 100),   -- percent
    brake        boolean     NOT NULL,
    drs          smallint    NOT NULL CHECK (drs IN (0, 12)),               -- 12 = flap open
    PRIMARY KEY (session_id, driverid, ts)
);
