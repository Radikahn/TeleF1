| Check | Rows | What it means | What we do |
| --- | --- | --- | --- |
| Lap times whose text and milliseconds disagree | 0 | The table stores every lap time twice. | None needed. Only milliseconds is used. |
| Pit stops whose text and milliseconds disagree | 0 | The table stores every duration twice. | None needed. Only milliseconds is used. |
| Finishing positions missing from one copy | 2 | Button and Sato, 2005 Australian Grand Prix. positiontext has a place and position is empty. | Repaired in v_clean_results. |
| Grid position recorded as 0 | 1,627 | Zero means a pit-lane start or no start. Read as a number, it would rank ahead of pole. | NULL in v_clean_results. |
| Pit stops of 5 minutes or more | 428 | Cars waiting in the pit lane during a red flag. The longest is 51 minutes. | Left out of v_clean_pitstops. |
| Laps of 10 minutes or more | 576 | Laps interrupted by a red flag. | Kept. Pace uses medians. |
| Race times that differ from the sum of the laps by over 1 s | 162 | 101 of them differ by a multiple of 5 seconds, which fits time penalties. Most of the rest are in races that were stopped. fn_gap_to_leader leaves penalties out. | Kept. |
| Drivers whose lap rows don't match their lap count | 89 | Out of 10,576 driver and race pairs with lap times. | Kept. No laps are invented. |
| Drivers with two results in one race | 85 | Early races let drivers share cars, so (raceid, driverid) is not a key of results. | Kept. resultid is the key. |
| Drivers without a three-letter code | 757 | Most drivers raced before codes existed. | Not used as a key. |
| 2023 laps without telemetry samples | 0 | Samples are generated from each lap, so every lap should have some. | None needed. |
