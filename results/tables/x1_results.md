| Index configuration             | Query                          |   Median (ms) |   p95 (ms) |   Pages | Plan                                 |
|:--------------------------------|:-------------------------------|--------------:|-----------:|--------:|:-------------------------------------|
| PK only (raceid, driverid, lap) | driver's career (driverid = 1) |         5.713 |      6.163 |   4,137 | Gather → Seq Scan                    |
| PK only (raceid, driverid, lap) | driver in one race             |         0.008 |      0.013 |       5 | Index Scan                           |
| PK only (raceid, driverid, lap) | one race (raceid = 1100)       |         0.065 |      0.178 |      29 | Index Scan                           |
| + B+-tree (driverid)            | driver's career (driverid = 1) |         1.003 |      1.106 |     486 | Index Scan                           |
| + B+-tree (driverid)            | driver in one race             |         0.008 |      0.012 |       5 | Index Scan                           |
| + B+-tree (driverid)            | one race (raceid = 1100)       |         0.06  |      0.063 |      29 | Index Scan                           |
| + B+-tree (driverid, raceid)    | driver's career (driverid = 1) |         0.951 |      3.693 |     487 | Bitmap Heap Scan → Bitmap Index Scan |
| + B+-tree (driverid, raceid)    | driver in one race             |         0.007 |      0.009 |       5 | Index Scan                           |
| + B+-tree (driverid, raceid)    | one race (raceid = 1100)       |         0.055 |      0.061 |      29 | Index Scan                           |
