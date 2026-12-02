| Index configuration   | Query               |   Median (ms) |   p95 (ms) |   Pages | Plan                                   |
|:----------------------|:--------------------|--------------:|-----------:|--------:|:---------------------------------------|
| no index              | equality (= 95000)  |         5.928 |      6.489 |   4,137 | Gather → Seq Scan                      |
| no index              | range (95.0–96.0 s) |         6.279 |      6.813 |   4,137 | Gather → Seq Scan                      |
| no index              | ORDER BY … LIMIT 10 |         8.809 |      9.032 |   4,209 | Limit → Gather Merge → Sort → Seq Scan |
| B+-tree               | equality (= 95000)  |         0.007 |      0.015 |      22 | Index Scan                             |
| B+-tree               | range (95.0–96.0 s) |         0.936 |      1.041 |   1,555 | Bitmap Heap Scan → Bitmap Index Scan   |
| B+-tree               | ORDER BY … LIMIT 10 |         0.005 |      0.008 |       4 | Limit → Index Scan                     |
| hash                  | equality (= 95000)  |         0.009 |      0.011 |      20 | Index Scan                             |
| hash                  | range (95.0–96.0 s) |         6.253 |      6.579 |   4,137 | Gather → Seq Scan                      |
| hash                  | ORDER BY … LIMIT 10 |         8.818 |      9.06  |   4,209 | Limit → Gather Merge → Sort → Seq Scan |
