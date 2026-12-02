-- Views and functions over the race data. Race 1104 is the 2023 Monaco Grand Prix.

-- Most wins
SELECT driver, races, wins, podiums FROM v_driver_career ORDER BY wins DESC LIMIT 5;

-- First five races of 2023
SELECT round, race, winner, pit_stops FROM v_race_summary WHERE year = 2023 ORDER BY round LIMIT 5;

-- Running order at the end of lap 50
SELECT * FROM fn_gap_to_leader(1104, 50) LIMIT 5;
