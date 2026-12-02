| Question | Test | Sample | Result | p |
| --- | --- | --- | --- | --- |
| Does starting place predict finishing place? | Wilcoxon signed-rank on each race's Spearman rho | 204 races, 2014–2023 | median rho 0.79 (95% CI 0.76 to 0.82) | < 0.001 |
| Do teams differ in pit-lane time? | Friedman, races as blocks | 20 races, 10 teams, 2023 | chi² = 42.4 (df 9), Kendall's W 0.24 | < 0.001 |

| Comparison | A | B | A median (ms) | B median (ms) | B / A | p (Holm) | Different? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| X2: Hash or B+-tree, exact lap time | B+-tree | hash | 0.007 | 0.009 | 1.29 | 0.519 | can't tell |
| X1: One or two columns, driver's career | + B+-tree (driverid) | + B+-tree (driverid, raceid) | 1.003 | 0.951 | 0.95 | 0.406 | can't tell |
| X3: B+-tree or BRIN, 30 seconds | B+-tree (ts) | BRIN (ts), 128 pages/range | 0.150 | 0.489 | 3.26 | 0.003 | yes |
| X3: B+-tree or BRIN, whole race | B+-tree (ts) | BRIN (ts), 128 pages/range | 13.361 | 11.616 | 0.87 | 0.003 | yes |
| X5: Three or four columns, window query | + B+-tree (driverid, raceid, lap) | + B+-tree (driverid, raceid, lap, milliseconds) | 7.492 | 7.424 | 0.99 | 0.519 | can't tell |
