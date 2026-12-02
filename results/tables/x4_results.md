| Index configuration        | Query      |   Median (ms) |   p95 (ms) |   Pages | Plan                                          |   Lossy blocks |   Rechecked rows |
|:---------------------------|:-----------|--------------:|-----------:|--------:|:----------------------------------------------|---------------:|-----------------:|
| no ts index                | 30 s       |        95.2   |    101.3   |  91,456 | Gather → Seq Scan                             |              0 |                0 |
| no ts index                | 10 min     |        89.3   |     92.1   |  91,456 | Gather → Seq Scan                             |              0 |                0 |
| no ts index                | whole race |       100.2   |    103.3   |  91,456 | Gather → Seq Scan                             |              0 |                0 |
| B+-tree (ts)               | 30 s       |         0.391 |      0.718 |   2,226 | Index Scan                                    |              0 |                0 |
| B+-tree (ts)               | 10 min     |        20.2   |     20.8   |  35,371 | Bitmap Heap Scan → Bitmap Index Scan          |              0 |                0 |
| B+-tree (ts)               | whole race |        86     |     96.8   |  92,266 | Gather → Bitmap Heap Scan → Bitmap Index Scan |              0 |                0 |
| BRIN (ts), 128 pages/range | 30 s       |        83.9   |     87.1   |  91,456 | Gather → Seq Scan                             |              0 |                0 |
| BRIN (ts), 128 pages/range | 10 min     |        86.6   |     90.2   |  91,456 | Gather → Seq Scan                             |              0 |                0 |
| BRIN (ts), 128 pages/range | whole race |        92     |     94.5   |  91,456 | Gather → Seq Scan                             |              0 |                0 |
| BRIN (ts), forced          | 30 s       |       134.4   |    138.3   |  91,460 | Gather → Bitmap Heap Scan → Bitmap Index Scan |         91,456 |        8,863,587 |
| BRIN (ts), forced          | 10 min     |       133     |    137.5   |  91,460 | Gather → Bitmap Heap Scan → Bitmap Index Scan |         91,456 |        8,821,437 |
| BRIN (ts), forced          | whole race |       138.1   |    141.6   |  91,460 | Gather → Bitmap Heap Scan → Bitmap Index Scan |         91,456 |        8,389,572 |
