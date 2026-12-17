# The three step outlook, tested on first releases

The ledger publishes one thing each month: the last observation, carried three
observation steps ahead, with no range around it. Every evaluation merged before
this one looks one step ahead, and the only ranges were built on revised values.
This report tests the record the ledger actually publishes at its own horizon, on
the values as they stood at each origin, beside the one step results already in
the repository. It then wraps both horizons in the three range methods of
[interval methods](interval-methods.md), feeding each one only the misses that
had been published when the range was issued. It does not change a forecast, a
record or an API response.

The [protocol](horizon-protocol.json) was merged before any three step number or
any range on first releases was computed. The [code](../src/horizon_backtest.py)
and the [saved results](horizon-results.json) are in the repository. The tables
below are printed from those results by
[a script](../tools/render_horizon_tables.py), and a test checks that this page
carries them unchanged.

## What was replayed

The series is `TSIFRGHT` from the same retained
[vintage table](../data/public/tsifrght-alfred-vintages.json) as the
[real time report](real-time-evaluation.md). For each target month from January
2020 to December 2025, at horizon 1 and horizon 3, the origin is the first vintage
that holds the month that many steps before the target. The forecaster sees every
month through that one, as published on that vintage, and nothing from a later
vintage.

At one step the forecasters are the monthly refit Ridge model, last observation
and the same month last year, as before. At three steps they are last observation,
which is the ledger's `last_observation_h3` policy, and the same month last year.
There is no three step Ridge policy, and writing one would change the forecasting
logic, so none exists here. Each forecast is scored two ways. First release is the
value of the target month on the first vintage that holds it. Latest value is its
value on the November 1, 2026 vintage.

## How the ranges were fed

A miss is the absolute error of a forecast against the first release of its
target. A range at an origin may use a miss only if its target's first release
vintage is dated on or before the origin vintage. That is the rule the
[protocol](horizon-protocol.json) fixes, and it matters more at three steps than at
one. At one step the origin vintage is the first release of the month before the
target, so the rule excludes nothing: the window ends the month before the target
on all 72 origins. At three steps the first release of a target arrives about two
months after the target month, so the window ends three months before the target
on 64 origins and two months before on 8. The most recent outcomes are simply not
published yet.

The window holds the 60 most recent known misses. The fixed method keeps the
60 most recent known misses at the first scored origin and never updates them. The adaptive method starts at a miscoverage of 0.1 and
adds 0.005 times 0.1 minus the miss indicator for every earlier scored target
whose first release is known at the origin. A miss indicator is 1 when the range
issued for that target did not cover its first release. The protocol says every
known miss in target order, and warm up targets never had a range issued, so only
the 72 scored targets feed the adaptive level. That reading is stated here because
the protocol did not spell it out. The adaptive miscoverage stayed between 0.0785
and 0.1105 in every cell, so no range was unbounded.

Warm up targets begin in September 2014 and are forecast under the same origin
rule, so the first scored origin has a full window of 60 known misses at both
horizons. Calibration always uses first releases, whichever outcome is scored. A
[test](../tests/test_horizon_backtest.py) fails if any range uses a miss whose
first release came after its origin, and fails when one is planted, as it also does
for an outcome fed to the adaptive update that was not yet published.

## Point errors

Lower is better, in index points. The one step rows match
[the real time report](real-time-evaluation.md) to three decimals, which checks that
this replay reads the same origins.

| Horizon | Forecaster | MAE, first release | MAE, latest value |
|---|---|---:|---:|
| 1 | Monthly refit Ridge | 1.878 | 2.494 |
| 1 | Last observation | 1.551 | 1.850 |
| 1 | Same month last year | 3.138 | 2.828 |
| 3 | Last observation | 2.282 | 2.403 |
| 3 | Same month last year | 3.149 | 2.831 |

The last observation forecast at three steps misses by 2.282 index points against
first releases, against 1.551 at one step. By year the three step error was 4.433
in 2020, 2.992 in 2021, 2.033 in 2022, 1.375 in 2023, 1.908 in 2024 and 0.950 in
2025, compared with 2.267, 1.758, 1.575, 1.067, 1.617 and 1.025 at one step. The
three step outlook is a worse forecast than the one step one in every year except
2025, and the gap is widest in 2020 and 2021. The mean of the first releases in
the period is 136.8, so an average miss of 2.3 points is under two percent of the
index, and the largest single miss at three steps was 12.3 points. The same month
last year is no better at three steps, at 3.149, and last observation still has the
lower error at both horizons on first releases. Scored on the latest values, the
three step last observation misses by 2.403 and the same month last year by 2.831.
Last observation is ahead of the seasonal comparator there too, by less.

## Ranges at one step

Each range is nominally 90 percent, so 72 origins expect about 65 covered. The
Wilson range treats the months as independent draws, and they are not, so read it
as a rough guide to how little 72 months can settle.

| Forecaster | Method | Outcome | Covered of 72 | Wilson 95% range | Mean width | Mean interval score | Kupiec p |
|---|---|---|---:|---:|---:|---:|---:|
| Monthly refit Ridge | fixed | first release | 61 | 74.7 to 91.2 percent | 6.85 | 12.86 | 0.162 |
| Monthly refit Ridge | fixed | latest value | 53 | 62.4 to 82.4 percent | 6.85 | 19.37 | below 0.001 |
| Monthly refit Ridge | rolling | first release | 63 | 77.9 to 93.3 percent | 9.14 | 13.40 | 0.494 |
| Monthly refit Ridge | rolling | latest value | 57 | 68.4 to 86.9 percent | 9.14 | 17.65 | 0.007 |
| Monthly refit Ridge | adaptive | first release | 65 | 81.3 to 95.2 percent | 9.49 | 13.28 | 0.937 |
| Monthly refit Ridge | adaptive | latest value | 58 | 70.0 to 88.0 percent | 9.49 | 17.32 | 0.016 |
| Last observation | fixed | first release | 66 | 83.0 to 96.1 percent | 7.00 | 10.97 | 0.628 |
| Last observation | fixed | latest value | 62 | 76.3 to 92.3 percent | 7.00 | 12.81 | 0.296 |
| Last observation | rolling | first release | 67 | 84.8 to 97.0 percent | 7.38 | 11.27 | 0.363 |
| Last observation | rolling | latest value | 64 | 79.6 to 94.3 percent | 7.38 | 12.57 | 0.757 |
| Last observation | adaptive | first release | 67 | 84.8 to 97.0 percent | 7.40 | 11.26 | 0.363 |
| Last observation | adaptive | latest value | 64 | 79.6 to 94.3 percent | 7.40 | 12.51 | 0.757 |
| Same month last year | fixed | first release | 65 | 81.3 to 95.2 percent | 16.20 | 22.42 | 0.937 |
| Same month last year | fixed | latest value | 67 | 84.8 to 97.0 percent | 16.20 | 21.84 | 0.363 |
| Same month last year | rolling | first release | 66 | 83.0 to 96.1 percent | 19.60 | 23.60 | 0.628 |
| Same month last year | rolling | latest value | 67 | 84.8 to 97.0 percent | 19.60 | 23.99 | 0.363 |
| Same month last year | adaptive | first release | 67 | 84.8 to 97.0 percent | 19.97 | 23.30 | 0.363 |
| Same month last year | adaptive | latest value | 69 | 88.5 to 98.6 percent | 19.97 | 23.74 | 0.065 |

On first releases the ranges around last observation held in 66, 67 and 67 of 72
months for fixed, rolling and adaptive, and every Wilson range contains 90
percent. The Ridge ranges held in 61, 63 and 65 months, and the same month last
year ranges in 65, 66 and 67 but at more than twice the width. Scored on the latest
values, the Ridge ranges fall to 53, 57 and 58 months and their Kupiec tests reject
the 90 percent target at the 5 percent level in all three. A likely
contributor is that the ranges were calibrated on misses against first releases
while the outcome was revised afterward, and the real time report puts the mean
revision from first release to latest value at 1.49 index points. This report does
not test that. It does not explain every row either, since last observation falls
much less and the same month last year does not fall at all.

Independence and conditional coverage at one step, on all 72 origins:

| Forecaster | Method | Outcome | Independence p | Conditional coverage p |
|---|---|---|---:|---:|
| Monthly refit Ridge | fixed | first release | 0.271 | 0.205 |
| Monthly refit Ridge | fixed | latest value | 0.001 | below 0.001 |
| Monthly refit Ridge | rolling | first release | 0.078 | 0.168 |
| Monthly refit Ridge | rolling | latest value | 0.001 | below 0.001 |
| Monthly refit Ridge | adaptive | first release | 0.133 | 0.323 |
| Monthly refit Ridge | adaptive | latest value | 0.003 | 0.001 |
| Last observation | fixed | first release | 0.494 | 0.704 |
| Last observation | fixed | latest value | 0.578 | 0.496 |
| Last observation | rolling | first release | 0.320 | 0.403 |
| Last observation | rolling | latest value | 0.908 | 0.947 |
| Last observation | adaptive | first release | 0.320 | 0.403 |
| Last observation | adaptive | latest value | 0.908 | 0.947 |
| Same month last year | fixed | first release | below 0.001 | below 0.001 |
| Same month last year | fixed | latest value | 0.025 | 0.053 |
| Same month last year | rolling | first release | below 0.001 | below 0.001 |
| Same month last year | rolling | latest value | 0.025 | 0.053 |
| Same month last year | adaptive | first release | 0.001 | 0.002 |
| Same month last year | adaptive | latest value | 0.001 | 0.001 |

The same month last year ranges, and the Ridge ranges against the latest values,
show misses that cluster, which the independence test flags. The ranges around last
observation show no such sign.

## Ranges at three steps

| Forecaster | Method | Outcome | Covered of 72 | Wilson 95% range | Mean width | Mean interval score | Kupiec p |
|---|---|---|---:|---:|---:|---:|---:|
| Last observation | fixed | first release | 62 | 76.3 to 92.3 percent | 7.80 | 16.05 | 0.296 |
| Last observation | fixed | latest value | 59 | 71.5 to 89.1 percent | 7.80 | 17.63 | 0.038 |
| Last observation | rolling | first release | 65 | 81.3 to 95.2 percent | 11.28 | 17.28 | 0.937 |
| Last observation | rolling | latest value | 65 | 81.3 to 95.2 percent | 11.28 | 18.51 | 0.937 |
| Last observation | adaptive | first release | 66 | 83.0 to 96.1 percent | 11.98 | 17.71 | 0.628 |
| Last observation | adaptive | latest value | 68 | 86.6 to 97.8 percent | 11.98 | 18.71 | 0.173 |
| Same month last year | fixed | first release | 64 | 79.6 to 94.3 percent | 16.40 | 22.40 | 0.757 |
| Same month last year | fixed | latest value | 66 | 83.0 to 96.1 percent | 16.40 | 21.73 | 0.628 |
| Same month last year | rolling | first release | 65 | 81.3 to 95.2 percent | 20.27 | 24.86 | 0.937 |
| Same month last year | rolling | latest value | 68 | 86.6 to 97.8 percent | 20.27 | 24.91 | 0.173 |
| Same month last year | adaptive | first release | 66 | 83.0 to 96.1 percent | 20.87 | 24.89 | 0.628 |
| Same month last year | adaptive | latest value | 68 | 86.6 to 97.8 percent | 20.87 | 25.17 | 0.173 |

On first releases the ranges around the three step last observation outlook held in
62, 65 and 66 of 72 months, with Wilson ranges of 76.3 to 92.3, 81.3 to 95.2 and
83.0 to 96.1 percent. All three contain 90 percent, and none of the Kupiec tests on
first releases rejects it. The fixed range is the narrowest at 7.80 index points
and the one that held least often. Rolling and adaptive are about 11.3 and 12.0
wide. Scored on the latest values, the fixed range held in 59 months and its Kupiec
test rejects the target at the 5 percent level (p 0.038). Nothing else at three
steps rejects it.

Three step origins that are one month apart share information, so the table above
treats 72 dependent months as 72 draws. The tests that respect the overlap use
targets three months apart, in three offsets of 24 origins each:

| Forecaster | Method | Outcome | Offset 0 Kupiec p | Offset 1 Kupiec p | Offset 2 Kupiec p | Independence p, offsets 0 1 2 |
|---|---|---|---:|---:|---:|---|
| Last observation | fixed | first release | 0.693 | 0.780 | 0.116 | 0.342 0.537 0.287 |
| Last observation | fixed | latest value | 0.116 | 0.693 | 0.116 | 0.915 0.342 0.287 |
| Last observation | rolling | first release | 0.780 | 0.780 | 0.693 | 0.537 0.537 0.320 |
| Last observation | rolling | latest value | 0.780 | 0.693 | 0.780 | 0.096 0.342 0.537 |
| Last observation | adaptive | first release | 0.780 | 0.286 | 0.693 | 0.537 0.763 0.320 |
| Last observation | adaptive | latest value | 0.780 | 0.286 | 0.286 | 0.096 0.763 0.763 |
| Same month last year | fixed | first release | 0.693 | 0.693 | 0.780 | 0.320 0.320 0.537 |
| Same month last year | fixed | latest value | 0.780 | 0.693 | 0.286 | 0.537 0.320 0.763 |
| Same month last year | rolling | first release | 0.693 | 0.693 | 0.286 | 0.320 0.320 0.763 |
| Same month last year | rolling | latest value | 0.286 | 0.780 | 0.286 | 0.763 0.096 0.763 |
| Same month last year | adaptive | first release | 0.780 | 0.693 | 0.286 | 0.096 0.320 0.763 |
| Same month last year | adaptive | latest value | 0.286 | 0.780 | 0.286 | 0.763 0.096 0.763 |

No offset rejects 90 percent coverage on its own, for any forecaster, method or
outcome, and no independence test rejects at the 5 percent level.

## Beside the earlier one step ranges

The ranges in [interval methods](interval-methods.md) were calibrated on residuals
of the latest vintage and scored on it, so their coverage is not a real time
result. They rest on revised values. The numbers below are copied from that
report's saved results:

| Forecaster | Method | Covered of 72 | Mean width | Mean interval score |
|---|---|---:|---:|---:|
| Monthly refit Ridge | fixed | 59 | 5.69 | 11.81 |
| Monthly refit Ridge | rolling | 66 | 7.45 | 11.78 |
| Monthly refit Ridge | adaptive | 66 | 7.72 | 11.73 |
| Last observation | fixed | 62 | 4.20 | 9.12 |
| Last observation | rolling | 65 | 5.55 | 9.35 |
| Last observation | adaptive | 66 | 5.64 | 9.30 |
| Same month last year | fixed | 67 | 18.20 | 21.62 |
| Same month last year | rolling | 69 | 18.03 | 20.83 |
| Same month last year | adaptive | 69 | 17.89 | 20.39 |

The real time ranges around last observation held in 66, 67 and 67 months at one
step against 62, 65 and 66 on revised values, and their mean interval scores are
higher (10.97, 11.27 and 11.26 against 9.12, 9.35 and 9.30). The two sets differ in
the data that calibrates them and in the outcome they are scored on, and this
report does not say which difference moved the scores. The Ridge ranges moved both ways on coverage (61, 63 and 65
against 59, 66 and 66). Nothing in either table is a ranking of methods, and the
differences are a few months of 72.

## What 24 origins cannot show

A Kupiec test on 24 origins rejects 90 percent coverage at the 5 percent level
only when the ranges miss no month at all or miss 6 or more, where about 2.4 are
expected. A range that missed 5 months in 24, twice as often as intended, passes.
On all 72 origins it rejects at 0, 1 or 2 misses or at 13 or more, where about 7.2
are expected. So these tests can flag a range that is badly wrong. They cannot
confirm that one is right, and a pass is not evidence of 90 percent coverage.

## Limits

1. ALFRED vintage dates are the dates FRED took the data in. They trail the BTS
   release by days or weeks, so this replay is slightly kinder than the real wait.
2. One observation step is not a calendar date. A three step origin is the first
   vintage that holds the month three before the target.
3. 72 dependent months of one national index, and 24 non overlapping origins per
   offset, are not a general result. No method was chosen as a winner and nothing
   was tuned or selected after the results.
4. Warm up misses are replayed. They were never issued as records, so the ranges
   show how the methods would have behaved and not how any record behaved.
5. The ledger's own records still carry no range, and neither does the API. Adding
   one changes a public record format and is a separate decision.
6. The estimator, its features, the build gate, the ledger policies and the three
   range methods are unchanged, and no published number changes. The years 2020 to
   2025 were inspected in the earlier studies, so none of this is an untouched test.

## Reproduce

```sh
python -m src.horizon_backtest --output ../horizon-attempt.json
python tools/render_horizon_tables.py
python -m pytest -q tests/test_horizon_backtest.py tests/test_horizon_report.py
```

The first command checks the vintage table against its manifest hash, replays every
origin and writes the results. The second prints the tables above.
