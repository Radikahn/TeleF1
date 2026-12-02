| Experiment   | Index             | Method   | Size    |   Build (s) |
|:-------------|:------------------|:---------|:--------|------------:|
| X1           | bx_lt_driver      | btree    | 3.8 MB  |        0.06 |
| X1           | bx_lt_driver_race | btree    | 3.8 MB  |        0.06 |
| X2           | bx_lt_ms_btree    | btree    | 5.3 MB  |        0.06 |
| X2           | bx_lt_ms_hash     | hash     | 16.3 MB |        0.2  |
| X3           | bx_ts_btree       | btree    | 186 MB  |        0.68 |
| X3           | bx_ts_brin128     | brin     | 40.0 kB |        0.47 |
| X3           | bx_ts_brin16      | brin     | 208 kB  |        0.47 |
| X4           | bx_tsh_btree      | btree    | 186 MB  |        1.05 |
| X4           | bx_tsh_brin128    | brin     | 40.0 kB |        0.45 |
| X5           | bx_lt_drl         | btree    | 16.9 MB |        0.08 |
| X5           | bx_lt_drlm        | btree    | 16.9 MB |        0.08 |
