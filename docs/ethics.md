# Bias, ethics and limitations

## Generated telemetry

Formula 1's live timing service needs a paid login, so the 8.9 million telemetry samples are generated from real lap times. That also means anyone can rebuild the same data without an account.

- **Good for:** testing indexes. What matters there is the number of rows, their size and their order in time, and all three are realistic.
- **Not good for:** anything about how a driver drove. Speed, gear, throttle and brake are not measurements.
- **How it's marked:** `session.source` is `synthetic`, and the web app says so. No statistical test uses it.

## Who is in the data

- **Uneven coverage.** Results go back to 1950, but lap times start in 1996 and pit stops in 2011. Only 140 of the 858 drivers have any lap times. Comparisons that need them leave out most of the sport's history.
- **Career totals favour recent drivers.** A win was worth 8 points in 1950 and 25 in 2023, and the season grew from 7 races to 22. `v_driver_career` adds up the points as they were awarded, so it shouldn't be used to rank drivers from different eras.
- **Nationality can mislead.** 158 drivers are listed as American, the second largest group. But 103 of them only ever raced the Indianapolis 500, which counted towards the championship from 1950 to 1960.
- **Only those who got there.** The data holds people who reached Formula 1. It can't say anything about who didn't get the chance, or why.

## How the results could mislead

- **Survivors.** Looking only at drivers who finished makes the starting place seem more important (0.79) than looking at everyone who started (0.64). Both numbers are reported.
- **Cause.** Starting place and finishing place both depend on the car. The analysis shows a link, not a cause.
- **Blame.** Pit-lane time includes the drive through the pit lane, waiting behind a teammate and repairs. It isn't a score for the mechanics.
- **Cleaning choices.** Leaving out red-flag stops and treating grid 0 as missing both change the results. The rules and the number of rows are in [data-preparation.md](data-preparation.md).
- **One computer.** The benchmarks ran on one Mac with the data in memory. Page counts should carry over to other computers better than times do. Plans that were forced are labelled "forced".

## Real people

- The database holds names, birth dates and nationalities of real drivers. They are public figures and the facts are about their sport, but many are private people now. The web app shows names, nationalities and race results, and never birth dates.
- The concurrency demo gives two real drivers penalty points that I made up. They are in a separate table, `demo.penalty_points`, the page says they are invented, and they are reset after each scene. They should never be quoted as a record.

## Permission to use the data

The [repository the dump comes from](https://github.com/svenvc/f1-mrd-database-psql) describes Ergast as a record of motor racing data "for non-commercial purposes". This is a course project, and the dump is downloaded by a script and not copied into this repository. The original Ergast terms page is no longer online, so check the terms again before using the data for anything else. This project has no connection to Formula 1.

## Access

- The charts use blue and orange, which stay distinct with common kinds of colour blindness. Labels or position repeat what the colour says.
- The charts of the statistical tests have text descriptions, and the same numbers are in tables.
- The web app works with a keyboard, and its tables can be read by a screen reader.
