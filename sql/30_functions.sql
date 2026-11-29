-- Stored procedures and functions.

-- sp_generate_telemetry(raceid)
-- Builds the race's telemetry from its real Ergast lap times. Every lap a driver completed becomes
-- samples every 270 ms (about 3.7 Hz, FastF1's car-data rate), starting at that lap's real start time
-- (lights out + the driver's earlier lap times). Speed follows a deterministic per-circuit
-- corner profile, scaled by the lap's pace, so slow laps (safety car, red flag, pit lap)
-- produce lower speeds. Gear, RPM, throttle, brake and DRS are derived from speed and its
-- trend. Noise comes from hashint8, so output is identical on every run and every machine.
--
-- Rows are inserted ORDER BY ts, so the heap is physically time-ordered, as with a live ingest.
-- Re-running for one race replaces its samples, but the new rows go to the end of the heap, which
-- breaks the physical time order. Rebuild with `make load telemetry` before benchmarking.
CREATE OR REPLACE PROCEDURE sp_generate_telemetry(p_raceid integer)
LANGUAGE plpgsql
AS $$
DECLARE
    v_start      timestamptz;
    v_circuit    integer;
    v_session_id integer;
BEGIN
    SELECT (r.date + r.time) AT TIME ZONE 'UTC', r.circuitid
      INTO v_start, v_circuit
      FROM races r
     WHERE r.raceid = p_raceid AND r.time IS NOT NULL;
    IF v_start IS NULL THEN
        RAISE EXCEPTION 'race % not found or has no start time', p_raceid;
    END IF;

    INSERT INTO session (raceid, session_type, start_time, source)
    VALUES (p_raceid, 'R', v_start, 'synthetic')
    ON CONFLICT (raceid, session_type)
        DO UPDATE SET start_time = EXCLUDED.start_time, source = EXCLUDED.source
    RETURNING session_id INTO v_session_id;

    DELETE FROM telemetry_sample WHERE session_id = v_session_id;

    INSERT INTO telemetry_sample
        (session_id, driverid, lap, ts, session_time, speed, rpm, gear, throttle, brake, drs)
    WITH laps AS (
        SELECT l.driverid, l.lap, l.milliseconds AS ms,
               coalesce(sum(l.milliseconds) OVER (PARTITION BY l.driverid ORDER BY l.lap
                        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) AS lap_start_ms
          FROM laptimes l
         WHERE l.raceid = p_raceid
    ),
    median AS (
        SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY milliseconds) AS ms
          FROM laptimes WHERE raceid = p_raceid
    ),
    samples AS (
        SELECT laps.driverid, laps.lap,
               laps.lap_start_ms + i * 270                       AS t_ms,
               2 * pi() * (6 + v_circuit % 7) * (i * 270.0 / laps.ms) + v_circuit AS angle,
               least(1.0, median.ms / laps.ms)                   AS pace,
               ((hashint8(i::bigint * 1000003 + laps.lap * 7919 + laps.driverid * 104729 + p_raceid)
                 & 1023) / 1023.0) - 0.5                         AS noise
          FROM laps
         CROSS JOIN median
         CROSS JOIN LATERAL generate_series(0, laps.ms / 270 - 1) AS i
    ),
    shaped AS (
        SELECT s.*,
               greatest(0, least(360, round(s.pace * (195 + 115 * cos(s.angle)) + 8 * s.noise)))::int AS spd,
               -sin(s.angle) AS trend                            -- > 0 accelerating, < 0 braking
          FROM samples s
    ),
    geared AS (
        SELECT sh.*,
               CASE WHEN sh.spd < 5 THEN 0 ELSE least(8, 1 + sh.spd / 42) END AS gr
          FROM shaped sh
    )
    SELECT v_session_id,
           g.driverid,
           g.lap,
           v_start + g.t_ms * interval '1 millisecond',
           g.t_ms * interval '1 millisecond',
           g.spd,
           CASE WHEN g.gr = 0 THEN 4000
                ELSE least(13000, round(7600 + 4200 * least(1.0, (g.spd - 42 * (g.gr - 1)) / 42.0)
                                        + 150 * g.noise))::int END,
           g.gr,
           CASE WHEN g.spd < 5 THEN 0
                ELSE greatest(0, least(100, round(62 + 70 * g.trend + 10 * g.noise)))::int END,
           g.trend < -0.8 AND g.spd >= 5,                        -- ~20% of samples, as in real races
           CASE WHEN g.lap > 2 AND g.pace > 0.9 AND cos(g.angle) > 0.85 THEN 12 ELSE 0 END
      FROM geared g
     ORDER BY 4, 2;                                              -- ts, then driver
END;
$$;
