| Index configuration                 | Query      |   Median (ms) |   p95 (ms) |   Pages | Plan                                          |   Lossy blocks |   Rechecked rows |
|:------------------------------------|:-----------|--------------:|-----------:|--------:|:----------------------------------------------|---------------:|-----------------:|
| PK only (no index starting with ts) | 30 s       |        56.9   |     61     |  34,721 | Index Scan                                    |              0 |                0 |
| PK only (no index starting with ts) | 10 min     |        60.6   |     62.4   |  43,401 | Index Scan                                    |              0 |                0 |
| PK only (no index starting with ts) | whole race |        91.2   |     97.8   |  91,401 | Gather → Seq Scan                             |              0 |                0 |
| B+-tree (ts)                        | 30 s       |         0.15  |      0.16  |      33 | Index Scan                                    |              0 |                0 |
| B+-tree (ts)                        | 10 min     |         2.785 |      2.948 |     582 | Index Scan                                    |              0 |                0 |
| B+-tree (ts)                        | whole race |        13.4   |     13.7   |   7,444 | Gather → Index Scan                           |              0 |                0 |
| BRIN (ts), 128 pages/range          | 30 s       |         0.489 |      0.537 |     132 | Bitmap Heap Scan → Bitmap Index Scan          |            128 |           10,199 |
| BRIN (ts), 128 pages/range          | 10 min     |         2.517 |      2.58  |     516 | Bitmap Heap Scan → Bitmap Index Scan          |            512 |            5,299 |
| BRIN (ts), 128 pages/range          | whole race |        11.6   |     11.8   |   4,996 | Gather → Bitmap Heap Scan → Bitmap Index Scan |          4,992 |            7,995 |
| BRIN (ts), 16 pages/range           | 30 s       |         0.411 |      0.427 |      65 | Bitmap Heap Scan → Bitmap Index Scan          |             32 |              887 |
| BRIN (ts), 16 pages/range           | 10 min     |         2.566 |      2.798 |     513 | Bitmap Heap Scan → Bitmap Index Scan          |            480 |            2,195 |
| BRIN (ts), 16 pages/range           | whole race |        11.9   |     17     |   4,961 | Gather → Bitmap Heap Scan → Bitmap Index Scan |          4,928 |            1,785 |
