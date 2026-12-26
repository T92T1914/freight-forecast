# Freight Forecast

[![CI](https://github.com/T92T1914/freight-forecast/actions/workflows/ci.yml/badge.svg)](https://github.com/T92T1914/freight-forecast/actions/workflows/ci.yml)
![Python 3.11 | 3.12 | 3.13](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

Seasonal demand affects storage, staffing and carrier capacity. This project
tests whether a model can improve on using the same month last year. An API,
container setup and monitoring surround the model so the whole process can be
run and inspected. The dataset is synthetic and does not
contain service records.

Monthly shipment volume forecasting on a seeded synthetic dataset, served
as a containerized API: scikit-learn, FastAPI, Docker, Kubernetes, Prometheus
and Grafana. The data models a seasonal logistics problem. These results are
not an evaluation on operational shipment records.

226 vs 327 MAE on 24 held out months, 31% under the seasonal baseline.
The training check fails if the model no longer beats that baseline on the
included dataset, which also fails the container build. It does not establish
how the model will perform on new operational data.

A separate [BTS index study](docs/real-data-evaluation.md) favors last observation
over the fitted model. Both comparisons are retained with their data and limits.

[Results](#results-beat-same-month-last-year) |
[Run it](#run-it) |
[Browser demo](https://t92t1914.github.io/freight-forecast/) |
[Local service evidence](docs/local-service-qualification.md) |
[Issuance ledger](docs/prospective-ledger.md) |
[Limits](#what-this-does-not-do)

<a href="docs/visual-example.md">
  <picture>
    <source media="(min-width: 1024px)" srcset="docs/freight-forecast-obscur-wide.png">
    <img src="docs/freight-forecast-obscur.png" alt="Recorded synthetic shipments over 24 test months. Model mean absolute error is 226 moves per month versus 327 for the same month last year. Each prediction uses prior observations." width="900">
  </picture>
</a>

Obscur preview of the saved synthetic result. Open the Clair
[wide](docs/freight-forecast-clair-wide.png) or
[stacked](docs/freight-forecast-clair.png) image, or
[inspect the values and SVG downloads](docs/visual-example.md).

* [Quickstart](#quickstart)
* [Results on synthetic shipments and the BTS index](#results-beat-same-month-last-year)
* [Run it](#run-it)
* [Architecture: how it fits together](#architecture-how-it-fits-together)
* [CI and release](#ci-and-release)
* [What this does not do](#what-this-does-not-do)
* [License](#license)

[Explore the browser demo](https://t92t1914.github.io/freight-forecast/) · [Open in Codespaces](https://codespaces.new/T92T1914/freight-forecast) · [Read in another language](https://github.com/T92T1914/T92T1914/blob/main/TRANSLATION.md)

Use Link to this example in the browser demo to share the selected result.
The URL keeps the example's visible label, and Back and Forward restore earlier
selections. These links inspect saved evidence. They do not run a new calculation.

The browser page offers Auto, Clair and Obscur. The [BTS reading report](https://t92t1914.github.io/freight-forecast/real-data.html)
adds a chart, all 72 saved test months, and separate Clair and Obscur SVG downloads.
It keeps the real index separate from the synthetic shipment examples and retains
the model's loss to last observation. [Generate the same report locally](docs/presentation.md)
without training again. Inter is used when installed, with a system font fallback
and no font downloads.

## Quickstart

```bash
make install
make train
make test
make serve
```

The plain commands behind each target are listed under [Run it](#run-it),
for machines without `make`. In a second terminal after starting the service:

```bash
curl -X POST http://127.0.0.1:8000/predict -H 'content-type: application/json' -d '{"month":"2025-01"}'
```

```json
{"month":"2025-01","predicted_volume":3297,"naive_same_month_last_year":3477,"trained_through":"2022-12-01"}
```

This example shows the forecast values. The full response also includes
`model_id` and `history_id`, which identify the loaded model and observation history.
Training on the included seeded dataset produces a model with these forecast values.
The model file is generated locally and is not committed to the repository. The API accepts only historical
months with a full lag history and the next unobserved month. Features are built
once per startup and indexed by month. [The serving tests](tests/test_api.py)
compare every supported response with uncached construction and verify refresh
after a data change.

Use `GET /forecast-window` before choosing a month. It returns the first and
last supported months, the last observation, the next unobserved month and the
model's training cutoff. The supported range includes historical queries.
Only one month beyond the loaded observations is forecastable. The response
comes from the same startup state as `/predict`, so clients do not need to
hardcode the dates in this example or discover the limits through failed requests.
Updating observations does not retrain the model. Restart the service after
replacing either file to load the new state.

```bash
curl http://127.0.0.1:8000/forecast-window
```

Code tour: [features and leakage guards](src/features.py) →
[chronological evaluation](src/train.py) → [API and metrics](src/serve.py) →
[tests](tests/) → [deployment evidence](VERIFICATION.md).

<a id="results-beat-same-month-last-year"></a>

## Results on synthetic shipments and the BTS index

The model averages 226 moves of error per month, compared with 327 for the seasonal baseline. This is a chronological test on synthetic data, with prior observations available for each prediction.
[Reproduce and inspect the values](docs/visual-example.md).

A second operating policy refits the model each month as new
observations arrive. That [monthly backtest](docs/backtesting.md) averages
245 vs 327 MAE over the same 24 target months. It beats the baseline overall
but loses in 2023, and it does worse overall than the original fixed model.
The report retains all monthly predictions, including the seven months where
the seasonal baseline wins. Running it does not replace the serving model.

A separate [evaluation on real data](docs/real-data-evaluation.md) applies the existing
estimator to BTS's seasonally adjusted Freight Transportation Services Index.
Policy selection uses 2010 to 2019 and the final comparison uses 2020 to 2025.
The selected model refitted monthly scores 1.778 MAE, against 1.260 for
last observation and 2.783 for the seasonal baseline, in index points.
It loses to last observation in every year in the final test. These are revised
historical index values, not shipment counts or a forecast replay using values published at the time.
The source snapshot, timing limits, protocol and all predictions are retained.
This evaluation does not replace the serving model.

The separate [residual interval experiment](docs/interval-methods.md) now adds
fixed, rolling and adaptive ranges around those saved predictions. Fixed Ridge
intervals covered 59 of 72 months. Rolling and adaptive Ridge intervals each
covered 66, with wider ranges. Last observation had lower mean interval score
than Ridge under all three methods. [Read all nine conditions and every year](https://t92t1914.github.io/freight-forecast/intervals.html),
or download all 648 issued intervals from that report. This is a retrospective
comparison on already inspected outcomes, without a new model fit, untouched
test claim or operational coverage guarantee. The API still serves point forecasts.

The [real time replay](docs/real-time-evaluation.md) repeats that BTS study on
the values each origin could have seen, from the retained ALFRED vintages of the
index. Against first releases the monthly refit model scores 1.878 MAE, against
1.551 for last observation and 3.138 for the same month last year. Against the
latest values the three score 2.494, 1.850 and 2.828. Last observation wins both
times, as it did before. The [same test on seven component series](docs/real-time-components.md)
has the model ahead of last observation on one series of seven and ahead of the
same month last year on all seven, against first releases. ALFRED vintage dates
trail the BTS release, so the replay is slightly kinder than the real wait. The
estimator did not change and nothing was tuned.

The [comparison tests](docs/forecast-comparison.md) ask which gaps in those two
replays can be told apart from noise. Their protocol was declared before any
test statistic was computed, after the average errors were known. Many gaps cannot be
told apart. The [planner walkthrough](docs/planner-walkthrough.md) explains what
the service returns and how far to trust it, for a freight planner, with a first
page for a reader who is not an engineer.

The [three step report](docs/horizon-evaluation.md) tests the outlook the ledger
publishes each month, which looks three steps ahead, on first releases. Its
protocol was merged before any three step number or any range on first releases
was computed. Last observation misses by 2.282 index points at three steps,
against 1.551 at one step. On first releases the three range methods held in 62,
65 and 66 of 72 months, and the Kupiec test rejected none of them. The 72 months
depend on each other and each non overlapping offset holds only 24 origins, so
the report shows little about how the ranges behave in a bad stretch. The ledger
records and the service still carry no range.

Using the same month last year gives this synthetic experiment a simple baseline.
The comparison asks whether the learned model adds value on the declared series.
The separate BTS study also includes last observation, which beat the learned
model there.

The first twelve months are spent filling the `lag_12` warm up, so the model
trains on 2018-01 → 2022-12 (60 months) and is evaluated on 2023-01 →
2024-12 (24 months), never seen during training:

| | MAE (moves) | MAPE |
|---|---|---|
| Seasonal naive, same month last year | 327 | 4.8% |
| Ridge on log(volume) | 226 | 3.4% |

31% lower error than the baseline. `src/train.py` exits non zero if the
model ever loses to the naive predictor, so a regression fails CI rather than
shipping quietly.

### How the numbers were measured

* MAE is the mean absolute error in moves per month. MAPE is the same
  error as a fraction of the actual volume. Both come from scikit-learn's
  `mean_absolute_error` and `mean_absolute_percentage_error`, applied to the 24
  held out months in `src/train.py`, for the model and for the naive predictor
  side by side.
* The naive predictor is literally the `lag_12` feature: the value observed
  twelve rows earlier in the same series the model is scored on.
* `python -m src.train` (or `make train`) prints the table above and refuses
  to save the artifact if the model loses.
  `tests/test_train.py::test_model_beats_seasonal_naive` asserts the same
  thing on every CI run, on a dataset rebuilt from the seed.
* What the numbers do and do not prove is spelled out under
  [What this does not do](#what-this-does-not-do): a point estimate on 24
  observations, with the error concentrated in the peak months.

Two modelling decisions worth naming:

* The target is `log(volume)`, not volume. Seasonality here is
  multiplicative, the summer peak scales with the overall level rather than
  adding a fixed number of moves, so the model fits in log space and
  `TransformedTargetRegressor` maps predictions back to move counts. Fitting
  raw volume asks a linear model to treat a 200 move miss in January as the
  same error as in July, which is not what a planner means by "wrong."
* Features can only see the past. `lag_12` (same month last year) and
  `roll_3` (previous quarter's mean) are both shifted before use, and any row
  without a full 12 month history is dropped. `build_features` also raises
  if the series has gaps or duplicate months, because those lags are computed
  by row position. With a missing month, "12 rows back" can stop meaning
  "last year" and silently give the model the wrong historical features.

## Run it

Every target in the Makefile is one plain command, listed by `make help`. The
equivalents are shown for machines without `make`.

```bash
make install     # pip install -r requirements-dev.txt
make train       # python -m src.train      regenerates data if missing, trains, evaluates
make backtest    # python -m src.backtest --output reports/backtest.json
make serve       # python -m uvicorn src.serve:app --reload   -> http://127.0.0.1:8000/docs
make test        # python -m pytest -q
make check       # ruff check + ruff format --check + pytest: CI's lint and test jobs
```

```bash
curl localhost:8000/health
curl -X POST localhost:8000/predict -H 'content-type: application/json' -d '{"month":"2025-01"}'
```

The container, the cluster and the monitoring stack:

```bash
make image       # docker build -t freight-forecast .     trains inside the build
make run         # limited nonroot API, read only, bound to 127.0.0.1:8000
make k8s         # kubectl apply -f k8s/                  deployment + service, probes wired
make monitor     # docker compose -f monitoring/docker-compose.yml up --build
                 #   API :8000, Prometheus :9090, Grafana :3000
```

### Verification

The [local service consumer](docs/local-service-qualification.md) checks an
exact trusted image with a nonroot identity, enforced resource limits and a
loopback port. It retains every response and latency under a declared workload,
startup refusals, normal shutdown and recovery. The monitoring stack also binds
its host ports to loopback. This scope is separate from the recorded cluster
experiment below.

`VERIFICATION.md` records what was executed and observed rather than intended:
identical predictions from the local run and the container, both replicas
reaching Ready behind the readiness probe on a k3d cluster, and Grafana's own
datasource returning `/predict` at 0.8 req/s with 70 observations in the
prediction histogram after a traffic burst.

## Architecture: how it fits together

```
  generate_data.py          features.py               train.py
  96 months, seed 2017  ->  lag_12 - roll_3      ->   Ridge on log(volume)
                            month dummies             trained on 60 months
                            (raises on a gap)                  |
                                                               v
                                                   beats the seasonal naive?
                                                        |            |
                                                    no  |            |  yes
                                                        v            v   226 vs 327 MAE
                                                     exit 1      model.joblib
                                               the build fails        |
                                                                      v
                                                             FastAPI, loaded
                                                               at startup
                                                                      |
                                        /health   /predict   /metrics <
```

`/metrics` is scraped by Prometheus and drawn by the Grafana dashboard in
[Monitoring](#monitoring). `k8s/` runs the same image behind liveness and readiness
probes.

The gate is the part worth noticing: the model has to beat "same month last
year" or `train.py` exits non zero, and because the Docker image trains
during its own build, a model that stops clearing the baseline fails the image
rather than shipping.

### What's in the box

```
src/
  generate_data.py        synthetic monthly volumes, fixed seed, shaped like PCS data
  features.py             lags, rolling mean, month dummies + the contiguity guard
  train.py                trains, evaluates against the naive, saves the artifact
  backtest.py             refits each month and records matched errors and provenance
  provenance.py           ties a saved model to its observations and evaluation
  serve.py                FastAPI app: /health, /predict, /metrics
  export_evidence.py      exports demonstration values from a saved model
  intervals.py            ranges around forecasts, built from earlier misses
  real_backtest.py        the same estimator on a frozen BTS freight index
  vintages.py             reads retained vintages so an origin sees only what it could
  real_time_backtest.py   the BTS study replayed on the values known at each origin
  real_time_panel.py      the same replay on the component series of the index
  horizon_backtest.py     one and three step replay with ranges, on first releases
  forecast_comparison.py  tests whether the gaps between methods stand out from noise
  bts_capture.py          retains BTS snapshot bytes and an availability bound
  bts_release.py          captures one BTS page and prepares an outcome for review
  ledger.py               keeps issued forecasts and outcome vintages
  ledger_bts.py           builds BTS point records from a validated snapshot
  ledger_score.py         scores committed records against first releases
tools/                    scripts for captures, reports, the site build and checks
tests/                    checks for the code, documents, manifests and workflows
Makefile                  the common commands, and CI calls the same targets
Dockerfile                trains during the build, so a broken model fails the image
.github/workflows/
  ci.yml                  lint, tests on 3.11 to 3.13, image build, every push
  access.yml              checks the dev container, builds the site, deploys it from main
  release.yml             a v* tag publishes the image to GHCR, a manual run is a dry run
k8s/                      deployment with liveness + readiness probes, service
monitoring/               Prometheus config, provisioned Grafana, dashboard JSON
data/
  shipments.csv           96 months (2017 to 2024), regenerable from seed 2017
  public/                 BTS freight index snapshot and ALFRED vintages or their hashes
  ledger/                 issued forecast records, one folder for each target month
  bts-captures/           a retained BTS page and the refusal it got
  units/                  the retained FRED page that states the index base
VERIFICATION.md           what was actually run and observed, with output
CHANGELOG.md              what changed, by milestone
```

The data is synthetic and says so. The shape is modelled on the JPPSO cycle, peak months carry factors summing to 7.45 against a 5,200/month base, which
puts the May to August window near 38,700 moves, with a slight year over year
drift and 4% noise. A fixed seed makes every number on this page reproducible.

### The API

The model loads once at startup. The API checks the `YYYY-MM` format,
calendar validity and supported forecast range. An unsupported month receives
a 4xx response with a reason. Startup also rejects incomplete or invalid
observed volume history before the service can return forecasts.
Responses are declared as models too, so `/docs` states the contract rather
than leaving a consumer to infer it from one example.

Each model call must return exactly one finite, nonnegative numeric value.
The service rejects strings, booleans and malformed result shapes with a 500
response before recording a prediction. Startup applies the same check.

```
GET  /health   -> {"status":"ok","model_loaded":true,"trained_through":"2022-12-01",
                   "test_mae":226.2,"test_mape":0.0335}
POST /predict  {"month":"2025-01"} -> {"month":"2025-01","predicted_volume":3297,
                                       "naive_same_month_last_year":3477,
                                       "trained_through":"2022-12-01"}
GET  /metrics  -> Prometheus exposition
GET  /docs     -> interactive OpenAPI documentation
```

`/health` reports the metrics the artifact was accepted on, so a deployed
instance can be asked what it actually is instead of what it was supposed to
be. `/predict` returns the naive number alongside its own, because a forecast
is only meaningful next to the thing it claims to beat.

### Monitoring

Three Prometheus series: request count by endpoint and status, request latency,
and a histogram of predicted volumes. Latency and error rates describe service health. The prediction histogram
adds a view of what the model is returning. A change in that distribution can
be worth investigating, but it does not establish accuracy or detect every
kind of drift without new observations.

![Retained Grafana dashboard from the container traffic example](docs/grafana-dashboard.png)

Retained container traffic example from `monitoring/docker-compose.yml`, twelve minutes of traffic
against the container. Two request bursts on `/predict`, p95 latency steady
around 8 to 9 ms, the `400` line showing out of range months being refused
rather than answered, and the prediction histogram sitting in the 3,000 to 14,000
moves per month band the model was trained on.

## CI and release

On every push, CI lints (ruff check and format), runs the tests on Python
3.11, 3.12 and 3.13, and builds the image, which retrains the model and fails
if it no longer beats the naive. Pushing a `v*` tag runs the checks again and
publishes the image to GitHub Container Registry as
`ghcr.io/t92t1914/freight-forecast:<tag>`.

A release from a version tag attaches signed build origin and SPDX inventory
attestations to the published manifest digest. The release workflow then pulls
that exact image and verifies its repository, workflow, tag, source commit and
inventory before recording success. The first tag, v0.1.0, published its image
and both attestations and then stopped at that check because of two wrong
arguments, which are fixed. Version 0.1.1 ran the whole path and passed. These attestations describe origin and
contents. They do not establish security or forecasting accuracy. See
[container origin](docs/container-origin.md) for consumer commands and the
separate verification gate for the first release.

## What this does not do

These limits would need to be addressed before use with operational data.

* The 226 MAE is a point estimate on 24 observations. It is lower than
  the baseline on this test set. Repeating the same seeded experiment checks
  reproducibility, not statistical certainty. A claim about general improvement
  would need more data and a comparison of paired prediction errors. The
  [monthly backtest](docs/backtesting.md) records paired errors under a refitting
  policy, but it uses the same synthetic series and is not independent evidence
  of accuracy on real shipments.
* The error is concentrated exactly where it matters. Split the held out months
  by season: peak (May to Aug) MAE is 418, off peak is 130. In relative terms
  they are close (3.83% vs 3.11% MAPE) because peak volumes are roughly three times
  larger, but capacity is committed in absolute moves, so the forecast is least
  precise in the four months anyone actually plans around.
* The data is synthetic. Its seasonal pattern was specified when the
  data was generated, so the model is recovering a pattern put there on purpose. That makes it a fair test of the pipeline and a weak test of the model.
  Real JPPSO data would bring regime changes (policy shifts, base realignments,
  a pandemic) that a 60 month linear fit has no way to anticipate.
* The API serves point predictions only. The separate offline interval
  experiment uses retained BTS forecasts and empirical residual ranges. It does
  not provide an operational uncertainty service or guarantee future coverage.
* The monitoring watches, it does not act. The prediction histogram shows
  the distribution of returned forecasts. It can prompt investigation, but it
  does not establish accuracy or diagnose drift. Nothing alerts on it or retrains
  the model. Model and observation
  identities, saved training history and implementation hashes are already
  [recorded and checked at startup](docs/model-provenance.md). Those identities
  distinguish loaded artifacts and histories. They do not create a monitoring
  response policy, a full external data registry or an accuracy guarantee.

## Prospective issuance ledger

The [local ledger](docs/prospective-ledger.md) retains predictions, information
cutoffs, source vintages, later observations and explicit corrections. It keeps
an unfavorable result without changing the serving model's promotion rule.
The [public view](https://t92t1914.github.io/freight-forecast/ledger.html) separates
real issuances, retrospective replays and synthetic workflow fixtures. Its
saved example contains no real issued forecast. The page lists the real records
committed in the repository separately, as awaiting release. Missing future
outcomes and unknown first releases remain visible.

The [official source capture](docs/source-capture.md) retains the actual CSV
and metadata bytes before preparing a real record. A successful capture can
establish that input values were available by retrieval completion while
leaving their exact first publication time unknown. That bound cannot establish
when a later outcome was first published.

The [retained outcome bulletin workflow](docs/prospective-ledger.md#inspect-a-retained-outcome-bulletin)
also offers a separate, bounded metadata inspection. It keeps the original
capture intact and exposes unverified leads without admitting an outcome.

The [future month outlook](docs/future-outlook.md) adds a separately declared
last observation policy for a target three observation steps after the latest
available month. It requires the target to remain in the future when issued.
With August observations available during October, its target is November.
The original one step policy still classifies a September estimate as a nowcast.
Neither path supplies prospective accuracy before qualified outcomes arrive.

One real record is now issued each month and committed before its target month
begins. The [first one](docs/prospective-ledger.md#issued-records) targets
December 2026 and was issued on November 16, 2026. It sits in
`data/ledger/2026-12-outlook/`. The second targets January 2027, was issued on
December 16, 2026 and sits in `data/ledger/2027-01-outlook/`. Neither has an
outcome. The December record can first be scored with the BTS release scheduled
for February 10, 2027 and the January record with the one scheduled for March
10, 2027. The [scoring command](docs/prospective-ledger.md#score-a-record),
`python -m src.ledger_score`, reads the outcome from a capture of the BTS release
for that month and refuses one taken after the next release.

## Serving performance

[Feature reuse measurement](docs/serving-performance.md): a matched local in process check measured 4.534 ms → 1.278 ms for one request shape, with identical predictions. The report includes raw samples, reproduction instructions and limits.

## Questions and contributions

To report a problem or a useful comparison, [open an issue](https://github.com/T92T1914/freight-forecast/issues) with a small runnable example. The [contribution guide](CONTRIBUTING.md) covers setup, checks and the evidence to include with a change.

## Engineering skills in this project

This project connects operational questions from logistics with the work of building and checking software. The forecast is one part. The rest is keeping its data boundary, failure cases and serving behavior visible.

- Model evaluation. Compare the forecast with a seasonal baseline on the same chronological test months. [Inspect the work](docs/backtesting.md).
- API design. Inspect the forecast window, input validation and monitoring in the serving layer. [Inspect the work](src/serve.py).
- Operating evidence. Follow the recorded container and monitoring checks, including their limits. [Inspect the work](VERIFICATION.md).

These are transferable skills for backend and MLOps work. The data is synthetic, so this is not evidence of savings or accuracy in a live logistics operation.

See [sharing previews](docs/sharing-preview.md) for the maintained link image and its source.

## License

MIT licensed. The full text is in [LICENSE](LICENSE).
