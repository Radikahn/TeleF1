-- Domain constraints added to the Ergast tables (the dump ships only PKs/FKs/UNIQUEs).
-- Every constraint was checked against the data first: no existing row violates one.
-- Idempotent: each constraint is dropped if present, then re-added.

-- laptimes ------------------------------------------------------------------
ALTER TABLE laptimes ALTER COLUMN milliseconds SET NOT NULL;
ALTER TABLE laptimes ALTER COLUMN position     SET NOT NULL;
ALTER TABLE laptimes DROP CONSTRAINT IF EXISTS laptimes_lap_check;
ALTER TABLE laptimes ADD  CONSTRAINT laptimes_lap_check          CHECK (lap > 0);
ALTER TABLE laptimes DROP CONSTRAINT IF EXISTS laptimes_milliseconds_check;
ALTER TABLE laptimes ADD  CONSTRAINT laptimes_milliseconds_check CHECK (milliseconds > 0);
ALTER TABLE laptimes DROP CONSTRAINT IF EXISTS laptimes_position_check;
ALTER TABLE laptimes ADD  CONSTRAINT laptimes_position_check     CHECK (position > 0);

-- pitstops ------------------------------------------------------------------
ALTER TABLE pitstops DROP CONSTRAINT IF EXISTS pitstops_stop_check;
ALTER TABLE pitstops ADD  CONSTRAINT pitstops_stop_check         CHECK (stop > 0);
ALTER TABLE pitstops DROP CONSTRAINT IF EXISTS pitstops_lap_check;
ALTER TABLE pitstops ADD  CONSTRAINT pitstops_lap_check          CHECK (lap > 0);
ALTER TABLE pitstops DROP CONSTRAINT IF EXISTS pitstops_milliseconds_check;
ALTER TABLE pitstops ADD  CONSTRAINT pitstops_milliseconds_check CHECK (milliseconds > 0);

-- results -------------------------------------------------------------------
ALTER TABLE results DROP CONSTRAINT IF EXISTS results_points_check;
ALTER TABLE results ADD  CONSTRAINT results_points_check   CHECK (points >= 0);
ALTER TABLE results DROP CONSTRAINT IF EXISTS results_grid_check;
ALTER TABLE results ADD  CONSTRAINT results_grid_check     CHECK (grid >= 0);        -- 0 = pit-lane start
ALTER TABLE results DROP CONSTRAINT IF EXISTS results_position_check;
ALTER TABLE results ADD  CONSTRAINT results_position_check CHECK (position > 0);     -- NULL = not classified
ALTER TABLE results DROP CONSTRAINT IF EXISTS results_laps_check;
ALTER TABLE results ADD  CONSTRAINT results_laps_check     CHECK (laps >= 0);

-- races ---------------------------------------------------------------------
ALTER TABLE races DROP CONSTRAINT IF EXISTS races_round_check;
ALTER TABLE races ADD  CONSTRAINT races_round_check CHECK (round > 0);
