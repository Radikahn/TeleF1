# Statistical analysis

Three questions, each with its own test. All three tests use ranks. Race results are already ranks, and pit stops and query times have long tails, so methods that assume a normal distribution would fit badly. The significance level is 0.05.

Run them with `make analysis`. The code is in `analysis/tests.py`.

## 1. Do drivers finish where they start?

![Histogram of one correlation per race. Most races are between 0.6 and 1, with a median of 0.79.](../results/charts/s1_grid_vs_finish.png)

**Method.** For each of the 204 races from 2014 to 2023, the Spearman correlation between starting and finishing place. Then one Wilcoxon signed-rank test on those 204 values. Testing all 3,423 finishes at once would be wrong, because drivers in the same race aren't independent: if one gains a place, another loses it.

**Result.** The median correlation is 0.79 (95% bootstrap interval 0.76 to 0.82, p < 0.001). It is above zero in 203 of 204 races.

**What it means.** Drivers who start near the front usually finish near the front. It doesn't prove that the starting place is the cause, because a fast car both qualifies well and races well.

**What could mislead.** Only drivers who were classified at the finish are counted. With every starter included and retirements ranked last, the median falls to 0.64.

## 2. Do teams differ in pit-lane time?

![Median pit-lane time of the ten 2023 teams compared with the race's median team. Red Bull is 0.55 seconds faster and Haas 0.44 seconds slower.](../results/charts/s2_pit_stops_by_team.png)

**Method.** The median pit-lane time of each team in each 2023 race, compared with a Friedman test. Every pit lane has its own length and speed limit, so the test only compares teams within the same race. It needs all ten teams in each race, which leaves 20 of the 22. Australia is out because Aston Martin has no usable stop there, and Hungary because Alpine has none.

**Result.** The teams differ (chi² = 42.4, 9 degrees of freedom, p < 0.001). Kendall's W is 0.24, where 0 means no pattern and 1 means the same order in every race.

**What it means.** The difference is real but modest. Between the fastest team (Red Bull) and the slowest (Haas) it is about one second in the pit lane.

**What could mislead.** The Friedman test says that some teams differ, not which ones. Many of the intervals overlap, so the order of neighbouring teams in the chart shouldn't be read as a ranking.

## 3. Are small differences between indexes real?

![Every recorded run for five pairs of indexes. The points separate only for B+-tree against BRIN.](../results/charts/s3_query_times.png)

**Method.** The large differences in the experiments are obvious without a test. Five comparisons are close enough for chance to matter. Each gets an exact Mann–Whitney test on seven runs against seven. Five tests give five chances of a false alarm, so the p-values are corrected with Holm's method.

| Comparison | Medians (ms) | Corrected p | Result |
|---|---|---|---|
| X3: B+-tree or BRIN, 30 seconds | 0.150 and 0.489 | 0.003 | Different |
| X3: B+-tree or BRIN, whole race | 13.361 and 11.616 | 0.003 | Different |
| X1: one or two columns | 1.003 and 0.951 | 0.406 | Can't tell apart |
| X2: B+-tree or hash, exact lap time | 0.007 and 0.009 | 0.519 | Can't tell apart |
| X5: three or four columns | 7.492 and 7.424 | 0.519 | Can't tell apart |

**What it means.** The B+-tree is faster for a short window and BRIN is slightly faster for a whole race. For the other three pairs, the time is no reason to choose either index. Size and pages read still are: the hash index is three times larger, and the four-column index in X5 reads 76 pages instead of 545.

**What could mislead.** "Can't tell apart" doesn't mean equal, because seven runs can miss a small difference. The runs were also made one after another on one computer, so they aren't fully independent. The comparisons were chosen after seeing the results.

## What isn't tested

No test uses the telemetry. It is generated from lap times, so a test would only describe the generator.
