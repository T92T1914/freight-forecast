# Retain a prediction before evaluating it

The local ledger keeps a prediction, the information available when it was
issued, and subsequent outcome vintages as separate records. An unfavorable
result remains evidence. Retaining it does not depend on beating a baseline.
The serving artifact's existing `model_mae < naive_mae` promotion rule is
unchanged.

The [public reading view](https://t92t1914.github.io/freight-forecast/ledger.html)
separates real issuances, retrospective replays and synthetic fixtures. Its
saved example contains no real issued forecast. The small invented fixture exercises
a first release, a revision, a missing release and an explicit correction.
The separately labeled BTS replay uses the retained July 2026 input vintage.
It is not a prediction issued before August began. On October 14, 2026 the
committed command created two separate local records, a September nowcast and a
November outlook under the declared [three step future outlook](future-outlook.md).
Neither appears in the public fixture. I have since lost the local database that
held them, before either one was observed, so neither was ever scored and
neither can be. I did not retype them. A record written now would carry an issue
time after the outcome, and a forecast scored without proof that it was issued
first proves nothing. No replacement is issued for either month. The saved
public fixture and original study are unchanged.

## Issued records

I issue one record each month and commit it before its target month begins, so
its issue time is public in the history of this repository. Each record sits in
its own folder under `data/ledger/` with the captured source, its receipts, the
database file and the JSON export. A record in the repository is the original
file, not a retyped copy.

The first is [December 2026](../data/ledger/2026-12-outlook/ledger.json). It
used the retained September 2026 snapshot, issued on November 16, 2026 at 17:39
UTC, and predicts 135.8 index points under the three step policy. The same month
last year was 137.0. The receipt establishes that the bytes were available by
capture, not their first publication time. The outcome would come with the
February 2027 release, so the record is unscored today. A commit date and a
database file are still my own record, so this is evidence of issue order, not an
independent timestamp.

The second is [January 2027](../data/ledger/2027-01-outlook/ledger.json). It
used the BTS data through October 2026, captured on December 16, 2026 at 07:10
UTC and issued five seconds later, and predicts 136.4 index points under the
three step policy, which is the October 2026 value, the last observed. The same
month last year was 135.6.
That capture also shows September 2026 revised from the 135.8 held in the first
record to 138.1. The first record keeps its own bytes and is not rewritten. I committed
and pushed this record on December 19, 2026, three days after the capture, so
the commit date is later than the issue time it states. The
receipt shows availability by capture, not first publication, and the outcome is
due with the March 2027 release.

## Scoring protocol

This protocol was written on December 24, 2026, before either issued record had
an outcome and before any scoring code existed. The command that applies it was
added on December 25, 2026, also before any outcome, and is described under
[Score a record](#score-a-record). The protocol applies to every real record
committed under `data/ledger/`.

### First release

The outcome of a record is the value for its target month in the BTS monthly
Freight TSI news release for that month. The value is read from a retained
capture of that release. A later release, or the dataset after a later release,
holds a revision and cannot stand in for it.

The existing observation checks also require a reviewed declaration that
names the publication, the original unrevised release and the units, each with
retained proof bytes. A person writes that declaration. The observation itself
is produced from the retained bytes.

A capture counts as the first release when all three of these hold.

1. It was retrieved on or after the date the release shows and before the date
   of the next scheduled monthly release, both read as US Eastern calendar days.
2. The release is recorded as the publication receipt, with the hash of the
   retained bytes.
3. The target month ended after the record's issue time, so no value for that
   month could have been published before the record was issued.

[BTS's 2027 schedule](https://www.bts.gov/newsroom/transportation-services-index-2027-release-schedule),
as read on December 23, 2026, puts the December 2026 data on February 10, 2027
and the January 2027 data on March 10, 2027. The December record can therefore
be scored from a capture retrieved from February 10 through March 9. The close
of the January window is the April release date. The closing date of a window
comes from a copy of the BTS schedule retained with its hash at scoring. If BTS
moves a release, the date the release itself shows opens the window and the
moved date of the next one closes it. If the next release has already appeared,
the window is closed whatever the schedule says.

The earliest successful capture in the window is final. A later capture with a
different value never replaces it. A release page that shows it was corrected
is refused.

### Publication time

The ledger requires a publication instant later than the issue time. When a
retained BTS source states the time of the release, that instant is recorded.
When the sources show only a date, the record takes 00:00 US Eastern on that
date and its publication basis says that this is a lower bound and not the
release time. A lower bound later than the issue time still establishes the
order. It never admits an outcome that the true instant would refuse. This is a
declared exception to the rule that date only evidence stays outside the ledger,
and the `review-observation` help text states it. In such a record
`publication_verified` covers the date and not the time. The scorecard marks the
instant with `published_at_is_lower_bound`.

### Refusals

Scoring is refused, with the rule named, in each of these cases.

* The capture was retrieved before the record's issue time.
* The capture was retrieved outside the first release window, including after
  the next release.
* The target month had ended when the record was issued.
* The publication instant is not later than the issue time.
* No release for the target month was captured, or the release does not hold
  exactly one value for that month.

A refused or failed capture can be repeated while the window is open. The
scored observation is appended by the command through the existing observation
checks and is never typed by hand. It goes into a copy of the record's database
under `data/ledger-scores/`, in a committed folder named after the record's, so
the committed record files keep their bytes.

### Scorecard

The scorecard uses the `first_release` outcome policy. Across all record
folders it selects the earliest issuance not excluded for each series, units,
target month, product and policy. For each scored record it reports the
absolute error of the record and the absolute error of the same month last year
value held in that record. The issued outlook is the last observation carried
three steps, so a separate last observation error would be the same number.

It also counts the records in these states.

* Committed: every real record under `data/ledger/`.
* Excluded: a committed record removed by a correction.
* Repeat: a committed record issued after the selected one for the same target.
* Scored: a selected record with an admitted first release. Admitted means the
  capture was retrieved inside the window and passed the observation checks,
  whenever the scoring runs.
* Pending: a selected record whose first release window has not closed and
  which has no score yet.
* Missing: a selected record whose window closed without an admitted first
  release. It is never scored against a later value.
* Lost: the two records of October 14, 2026 described above. They are counted
  here and are not among the committed records.

The scorecard shows 2.282 index points, the mean three step error of the last
observation in the [three step replay](horizon-evaluation.md), as a labeled
reference. It is a replay over 2020 to 2025 and no test compares a record
against it.

No significance test runs until 24 records have been scored. The count is a
judgment, two years of monthly outlooks, matching the 24 test months of the
original study. One or a few errors cannot separate the two methods, and three
step outlooks issued monthly overlap, so their errors are not independent. The
test to apply at 24 will be declared in this section before it is run.

## Record and identity boundaries

`src.ledger.Ledger` uses a local SQLite database. Each append contains a caller
idempotency key, a content identity from the existing `src.provenance.digest`,
and the actual local recording clock. The first issuance identity remains the
reference for observations and corrections. Retrying the same key and contents
returns the original event. Reusing a key for different contents fails.

An issuance records the series, units, target month, product classification,
issue timestamp with offset and timezone convention, source publication and
retrieval clocks, available through month, exact snapshot byte hash and
canonical history identity. It also retains model, feature and policy
identities, training cutoff, horizon, prediction and both baselines. Hashes
identify content. They do not authenticate the author or establish an
independent issuance timestamp.

The BTS adapter uses the existing snapshot validator. It rejects modified
bytes, incompatible metadata and an incomplete calendar before constructing
the record. Its byte identity comes from the manifest verified against the
same buffer used to parse the history. Replacing or removing the file after
that read does not change the captured vintage. This does not preserve a copy
of the source file or authenticate its publication.
BTS values are index points with the 2000 average equal to 100.
They are not synthetic shipment counts.

The adapter's declared point policy carries forward the last observed month.
Its seasonal comparator uses the same month a year earlier. This small policy
requires no new fitted model and supplies no uncertainty interval. The original
one step policy supports the immediately subsequent target. A separate
`last_observation_h3` policy supports exactly three observation steps and requires
a future target. Its seasonal comparator uses the actual target month one year
earlier. It supplies no fitted model or uncertainty interval. Ridge remains a
one step policy. All other horizons are rejected. A model that happens to have a
hash is not permission to invent another feature contract.

`real_issuance` requires a current issuance clock and either an inspected exact
publication receipt or a matching official HTTP availability capture. The latter
establishes that the retained bytes were available by capture completion. It
retains `published_at: null` and `publication_verified: false`, with a separate
`availability_receipt` joined to the source URL, retrieval clock, raw byte digest,
canonical history and last month. It does not establish the first publication
time. Backdating more than five minutes is rejected. A one step target whose
month has begun is an `elapsed_period_nowcast`, not a future forecast. A
three step target that has begun is refused. An exact retry reconstructs its
original issuance clock and must match the retained contents, even after its
target month begins. That exception cannot create a new backdated record under
another key. A
`retrospective_replay` has its own classification and cannot enter the real
issuance cohort. The implementation checks supplied evidence, not the truth
of a caller's verification label. Inspect the original publication before
setting that label.

## Publication and the current BTS gap

This example describes the retained September snapshot, not a live check of
current BTS releases.

The retained [snapshot manifest](../data/public/bts-freight-tsi-2026-09-24.json)
covers January 2000 through July 2026. Its retrieval clock and dataset update
clock do not establish the exact publication time of every value in that
vintage. The [BTS release schedule](https://www.bts.gov/newsroom/transportation-services-index-release-schedule)
lists the August release for October 14, 2026. A schedule is not proof that
a release occurred or that particular bytes were available.

On September 30, July's immediately subsequent target is August, an elapsed
period. The one step adapter therefore cannot use this snapshot to produce a
genuine future September or October forecast. No real issuance was created
to fill the public table. A current, inspected source publication and a
compatible immediately subsequent target are separate requirements for a
one step future issuance. The declared three step outlook addresses that
publication lag using a separate policy identity. It still requires actual
source availability and a target that has not begun. No polling service or
schedule is installed.

The [three step report](horizon-evaluation.md) replays that outlook on the values
published at each origin. Last observation carried three steps missed first
releases by 2.282 index points on average over 2020 to 2025, against 1.551 at one
step and 3.149 for the same month last year at three steps. The ranges built
around it held in 62, 65 and 66 of 72 months under the fixed, rolling and adaptive
methods, and none of the three Kupiec tests on first releases rejects 90 percent.
Those ranges are a replay of how the methods would have behaved. No record in the
ledger carries a range, and the report leaves that format unchanged.

The [historical BTS evaluation](real-data-evaluation.md) remains unchanged.
Last observation beat the fitted model on that latest vintage retrospective
comparison. The [BTS revision policy](https://www.bts.gov/browse-statistical-products-and-data/transportation-economic-trends/revision-policy-tsi)
also explains why today's revised historical values cannot be relabeled as
past first releases.

## Inspect a retained outcome bulletin

`tools/capture_bts_release.py` can retain an official monthly bulletin and prepare
a frozen candidate for separate ledger review. For a saved capture, inspect its
metadata without another network request:

```sh
python tools/capture_bts_release.py inspect-metadata --capture reports/retained-bulletin --output reports/bulletin-metadata
```

Use an actual capture directory containing `body.bin`, `capture.json` and
`release.json`, and a new output directory. The separate `metadata.json` report
retains inert script text, source locations, original file hashes and preview
limits. It leaves the canonical capture files and their identities unchanged.
An empty, truncated or incomplete preview is labeled accordingly.

These are unverified leads. A metadata timestamp does not establish publication,
first release value identity or admission. Candidate preparation still needs the
existing explicit evidence gates. The supported `review-observation` ledger
command checks the matching frozen `observation.json` payload from a complete
candidate marked `ready_for_ledger_review`, without recording it or reserving its key.
An exact retry reuses the saved payload and key. A new capture with a different
retrieval clock is a different capture. See the command's `--help` for the
capture and preparation arguments. None of these release tool commands appends
an observation.

## Score a record

`python -m src.ledger_score` applies the scoring protocol. It reads the records
under `data/ledger/` and the completed captures under `data/bts-captures/`. An
attempt that failed is kept there and is never read as a release. No command
polls BTS, so each capture is run by hand.

Four steps score the December 2026 record once BTS has published its release.

1. Capture the bulletin for the target month into a new folder.
2. Capture the BTS schedule for the year on the same day or later. It gives the
   day the window closes, and a copy older than the bulletin could miss a move.
3. Write `review.json` beside the captured bulletin, with the retained proof
   files it names. The publication proof has to be the captured bulletin itself.
   The unit proof has to be a retained copy of a source that gives the index
   base. `whole_page_read` states that a person read the whole page and found
   nothing that says it was changed, and `wording_read` quotes each phrase the
   command finds suspicious. Once the rest of `review.json` is written, a
   rehearsal prints the phrases that are not quoted yet. The
   [synthetic declaration](../tests/fixtures/score-release/release-2026-09/review.json)
   shows every field. A real one uses `reviewed_source_declaration` as its
   `evidence_scope`.
4. Rehearse the score with `--check`, which writes nothing, and then run it.

The retained unit proof is a copy of the
[FRED page of the series](../data/units/fred-tsifrght-2026-12-26/page.html),
taken on December 26, 2026, with its
[receipt](../data/units/fred-tsifrght-2026-12-26/receipt.json). The source of the
statement is FRED, which names BTS as the source of the series and gives its
units as Index 2000=100, Seasonally Adjusted. It is not a BTS page. For a
declaration, copy it into the capture folder, name its FRED address as the `url`
of `unit_evidence` and say in `basis` that the statement is from FRED.

A secret scanner may flag a `key=` value in the copy. It is part of a link that
FRED puts on the public page to its own ALFRED graph. The copy stays as it was
served, because its hash covers every byte.

```sh
python tools/capture_bts_release.py capture --url BULLETIN_ADDRESS --output data/bts-captures/2026-12
python tools/capture_bts_release.py capture-schedule --url https://www.bts.gov/newsroom/transportation-services-index-2027-release-schedule --output data/bts-captures/2027-schedule
python -m src.ledger_score --target 2026-12 --check
python -m src.ledger_score --target 2026-12
```

The command copies the record's database to `data/ledger-scores/`, appends the
observation there and rebuilds `data/ledger-scores/scorecard.json`. The whole run
is first done in a temporary copy, so a refused run leaves no score behind. When
captures for two unscored months are retained, both months are given in one run,
each with its own `--target`. Without `--target` the command only rebuilds the
scorecard, which is needed after a new record is committed. With `--check` alone
it compares the saved scorecard with every record and capture retained now, and
exits 1 if they differ.

A bulletin can describe the revisions of earlier months, as the one for October
2026 does, so words such as revised or updated do not show that the page itself
was changed. The command finds each phrase that uses one, four on that bulletin,
and prints those the declaration does not quote yet. No list of words is
complete, so finding none proves nothing, and the declaration rests on a person
reading the whole page.

The command takes a release time only from the `meta` tags that the capture keeps
in `release.json`, from one with publish in its `name` or `property`. The capture
keeps a tag when its `name` contains date, time, publish or modified, and goes by
`property` only when the tag has no `name`. The time has to be in ISO 8601 form
with a UTC offset and fall on the release date. 00:00 US Eastern does not count,
because a date alone can turn into it. A time found this way has to be the one
recorded.

The protocol records the release time wherever a retained BTS source states it,
and the command is narrower than that. It does not read a time in a tag the
capture left out or in another form, such as a `time` element or embedded JSON.
It requires the lower bound for such a release, and the scorecard marks the
instant as one.

When the server's own clock puts a capture on a later day than the local clock,
the later day decides whether the window was open.

A record stays pending until something retained shows that its window closed. That
is a capture of a later release, or a schedule copy retrieved on or after the day
planned for the next release. A planned day alone is not enough, because BTS can
move it.

A scored copy holds its record and one observation, and a copy with anything else
is refused. If a declaration was wrong, only the scored folder is removed in a
commit and the month is scored again. The captures stay, which keeps the value the
same. A removed capture shows only in the history of the repository. A record
excluded after it was scored is counted as excluded, and the scorecard says that
it had a score. Its copy still has to hold the record and one observation, and is
no longer compared with the capture.

A refusal exits 2 and prints its rule.

| Rule | What stopped the score |
| --- | --- |
| `capture-before-issue` | The capture is older than the record. |
| `capture-outside-window` | The capture was retrieved before the release date, or on or after the day of the next release, by the local clock or the server's. |
| `target-ended-at-issue` | The target month had ended when the record was issued. Other records for that month are still scored. |
| `publication-not-after-issue` | The publication instant is not later than the issue time. |
| `no-first-release` | No completed capture of the release for the target month is retained. |
| `schedule-not-retained` | No schedule copy retrieved on the day of the capture or later gives the date of the next release. |
| `corrected-release` | The declaration does not state that the whole page was read, or does not quote a phrase that could be a correction notice. |
| `publication-receipt` | The publication proof is not the captured bulletin. |
| `publication-time` | The instant differs from the time the command reads on the page. Without such a time, it is not 00:00 US Eastern labeled as a lower bound. |
| `observation-review` | The declaration is missing or an existing observation check rejected it. |
| `damaged-capture` | Retained bytes differ from their receipt, an attempt has neither a receipt nor a failure record, or its clock is in the future. |
| `record-changed` | The events or rows of a record and its export disagree, a folder holds anything but one real record, or a score has no record. |
| `score-changed` | A scored copy was edited, or it differs from what its capture and declaration produce. `prepared_at`, `limitation` and `retry` have to be present in `candidate.json`, and their contents are not compared. |
| `unscored-capture` | Another record has an admissible capture and no score. |
| `no-selected-record` | No selected record has that target month. |

Synthetic fixtures under `tests/fixtures/` cover a release scored on time and
each refusal the protocol lists. `tools/score_fixtures.py` writes them into a new
folder and never replaces one.

```sh
python -m src.ledger_score --fixture tests/fixtures/score-release --check
python -m src.ledger_score --fixture tests/fixtures/score-refused-revision --check
```

The first exits 0. In the second only the October 2026 release is retained,
which shows September 2026 revised from 135.8 to 138.1, so the command refuses
with `no-first-release`.

## Local workflow

Use the existing development environment from the repository root. These
commands do not train, publish a model or modify the serving artifacts.

```sh
python tools/ledger_fixture.py --db reports/ledger-demo.sqlite --output reports/ledger-demo.json
python -m src.ledger --db reports/ledger-demo.sqlite export --output reports/ledger-latest.json --outcome-policy latest_available
python -m src.ledger_bts --data data/public/bts-freight-tsi-2026-09-24.csv --manifest data/public/bts-freight-tsi-2026-09-24.json --kind retrospective_replay --db reports/bts-ledger.sqlite --key july-vintage-replay
python -m src.ledger --db reports/bts-ledger.sqlite export --output reports/bts-ledger.json
```

To submit a reviewed record rather than a generated fixture:

```sh
python -m src.ledger --db reports/local-ledger.sqlite issuance --key issuance-001 --record issuance.json
python -m src.ledger --db reports/local-ledger.sqlite observation --key release-001 --record observation.json
python -m src.ledger --db reports/local-ledger.sqlite correction --key correction-001 --record correction.json
```

The [saved example](ledger-fixture.json) supplies complete field shapes. Its
values and publication clocks are visibly synthetic. They are not source
receipts to reuse for a real issuance. For a real BTS record, the adapter also
accepts `--publication-record` containing `published_at`,
`publication_verified` and `publication_basis`. Only pass inspected evidence.
Alternatively, pass `--availability-record` from a retained official capture.
Those options are mutually exclusive. The adapter validates the receipt against
the same bytes and history that supply its prediction. The original horizon
default is one. To issue the predeclared future product from an eligible capture:

```sh
python -m src.ledger_bts --data reports/bts-capture/source.csv --manifest reports/bts-capture/manifest.json --availability-record reports/bts-capture/availability.json --kind real_issuance --horizon 3 --db reports/outlook.sqlite --key future-outlook-001
```

Use actual retained capture paths and a deliberate unique key. This example does
not establish that a release, eligible target or real issuance exists.

An observation matches the original issuance's target, series and units.
`first_release`, `revision`, `latest_snapshot` and `unavailable` remain
different states. A revision references its observed predecessor. An
unavailable first release has no value or invented hash. A correction names
the event being excluded and its reason. It leaves that event intact. Append
a separately identified replacement when needed.

For a real issuance, an observed outcome's declared publication must be
strictly later than the original issue timestamp. Retrieving an older release
later does not make it a later outcome. Equal instants, including timestamps
written with different offsets, do not establish that order. Append and
readback enforce the same check for forecasts and elapsed period nowcasts.
Unavailable outcomes, explicit replays, synthetic fixtures and corrections
retain their separate behavior. This checks consistency of supplied clocks.
It does not authenticate publication or prove that no earlier value existed.
An input availability receipt is rejected on observation sources. Capturing an
outcome after issuance cannot prove that its first publication followed issuance.
That receipt cannot fill an unknown first release or authorize an outcome score.

For a transcribed first release, exclude the incorrect observation explicitly,
then append a new `first_release` observation whose `supersedes_event_id`
references that excluded record. A second uncorrected first release is
rejected. The original value and the correction both remain in the history.

## Transaction and evaluation behavior

The database uses a rollback journal, `synchronous=FULL` and an explicit
`BEGIN IMMEDIATE` transaction. SQLite serializes writers. Each connection
waits at most ten seconds for its lock, then fails visibly. An interrupted
transaction rolls back without exposing a partial event. Updates and
deletions through ordinary SQL are rejected by triggers. This is application
retention, not a security boundary against an owner who can edit the database
or remove those triggers. SQLite's [atomic commit explanation](https://www.sqlite.org/atomiccommit.html)
describes its filesystem and hardware assumptions.

Records are limited to 64 KiB. Connections close after each operation.
Keep the database on a supported local filesystem and back it up through
SQLite's backup interface while active, or copy it only when closed. Do not
copy a live database without its journal or put it on an unreliable shared
filesystem and infer durability from passing local tests.

Derived JSON and HTML are rebuilt from the event history.

JSON export rejects the database path, its standard SQLite sidecar paths and
existing file aliases to that storage. It validates and serializes the complete
view before writing an adjacent temporary file, then replaces the destination
only after that file is flushed and closed. A failure before replacement leaves
the previous JSON output and retained database intact. If an interruption
arrives after replacement has completed, the new complete snapshot may already
be present. Inspect the destination before retrying. Cleanup preserves the
original error and never rolls back a potentially completed replacement. The
fixture command uses the same export path checks before adding its synthetic
records. These checks protect ordinary local use. They do not defend against
concurrent path changes or establish power loss durability for the exported file.

Readback checks each event's content identity and its link to an earlier
original issuance before deriving a view. It also validates issuance contracts
and availability joins at the retained recording clock. Observation targets,
revision predecessors and correction targets must agree with that issuance. An
inconsistent restored or modified link fails visibly rather than attaching
an outcome to another prediction. These checks do not authenticate the
database or repair its records.

The default outcome policy is `first_release`. `latest_available` is an explicitly different
evaluation. It selects the latest publication clock, with append sequence as
the tie break. An unknown first release remains unobserved in the default
view even when a latest snapshot exists.

Within each series, units, target, product and policy cohort, the earliest
non excluded issuance is selected. Later issuances remain visible as repeats.
Outcome revisions never add an independent forecast. Metrics remain separate
by real, replay and fixture evidence, product classification and policy.
Every view includes target coverage, scored counts, missing outcomes,
excluded records and repeat counts. A correction can change evaluation, so
inspect the retained correction history alongside any new metric.

```sh
python -m pytest -q tests/test_ledger.py tests/test_ledger_bts.py tests/test_ledger_report.py tests/test_ledger_score.py
python tools/build_site.py
```

The checks exercise concurrency, conflicting retries, interruption and
restart, revised and delayed outcomes, incompatible artifacts, invalid
values, failed reconciliation and deterministic view recovery. The process
interruption fixture exits an owned helper during an uncommitted transaction.
It does not simulate a power failure or prove every storage device safe.
