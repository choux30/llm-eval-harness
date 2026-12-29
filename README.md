# LLM Eval Harness

Test a change to a planner or model against fixed cases, inspect the differences and stop a merge when quality drops. The recorded demo runs locally for **$0 in API calls**. No account or API key is required. All 30 cases are synthetic and were visible during development. The results measure regression on known examples.

**[Try the live demo](https://evals.kaseymerschoff.com/)** · [Offline report](demo/recorded/index.html) · [Verification](docs/verification.md) · [Metrics](docs/metrics.md) · [Dataset](datasets/README.md)
Previous demo mirror: the old ChatGPT Sites link is kept as a labeled backup for one week.

For offline use, download the report and open it in a browser if your file viewer shows HTML source. The HTML contains all three recorded runs. The report needs no web server.

## Two well-cited mistakes

One fictional notice has an unreadable reply date. Another asks exactly how many days a review will take. In both cases a search returns a related source. Neither source supplies the requested fact. What happens if the planner uses that first search result anyway?

Run 3 answered both questions. Every claim still carried a recognized citation. The missing-evidence category fell from **2/2 to 0/2** and the gate failed. A reviewer can see the two cases, S18 and S28, without reading the other 28.

| Run on cp2000-notices v1.0.0 | Exact match | Action only | Claims cited | IDs valid | Format | False answers | Composite |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 · First result | 20/30 (66.67%) | 28/30 | 26/26 | 26/26 | 30/30 | 2/6 | 82.00% |
| 2 · Local planner | 30/30 (100%) | 30/30 | 31/31 | 31/31 | 30/30 | 0/6 | 100% |
| 3 · Weakened planner | 28/30 (93.33%) | 28/30 | 33/33 | 33/33 | 30/30 | 2/6 | 95.33% |

The original CP2000 evaluator checks the action **and** the required evidence cards. Eight baseline answers took the right action but selected incomplete or incorrect evidence. Calling 20/30 an action-only score would hide that distinction. See [the frozen output rows](tests/original_results.json) and [the recorded database](demo/recorded/runs.sqlite).

## Two-minute walkthrough

1. Open the report on **Run comparison**. The candidate is the deliberately weakened planner. It broke three checks. The overall score fell 4.67 percentage points, missing-evidence accuracy fell 100 points and two critical cases regressed.
2. Select **S18**. Read the question, then expand the answer key and raw output. The cited card describes the reply date rule. The case lacks the date itself. Press Escape to return.
3. Select **See planner improvement**. Moving from the first result to the constrained planner fixes 10 cases and leaves 20 unchanged. Inspect S01 to see which evidence the first hit missed.
4. Open **Run history**, select a run and expand the metric breakdown for the component scores and denominators.

| First result to local planner | Local planner to weakened planner |
|---|---|
| [![Passing gate with ten improved cases](docs/improvement.png)](docs/improvement.png) | [![Failed gate with S18 and S28](docs/regression.png)](docs/regression.png) |

## Run it on a Mac or Linux

From the extracted project folder, use Python 3.11 or newer. The first setup downloads Python packages. The evaluations themselves run offline.

~~~bash
bash demo.command
~~~

The script creates a virtual environment, installs the project, runs the test suite and writes a fresh database and report under build. On macOS the report opens automatically. Expect 20/30, 30/30, 28/30, then PASS and an intentional FAIL. The script succeeds only if the demonstration catches the expected cases.

To use the CLI directly from the project root, activate the environment and choose a fresh database. IDs below assume an empty database.

~~~bash
source .venv/bin/activate
export EVAL_DB=build/experiment.sqlite
evalharness run --dataset cp2000-notices --target first-result-baseline
evalharness run --target local-planner --baseline --note "Reference with missing-evidence checks"
evalharness run --target config/targets/weakened-planner.yaml
evalharness list --dataset cp2000-notices
evalharness compare --baseline 1 --candidate 2
evalharness report --run 3 --baseline 2 --format html --out report.html
evalharness gate --baseline 2 --candidate 3
~~~

The last command exits 1 by design. Run once per change and keep the dataset fixed. Every command accepts --json and --db. Use **rescore --run 2** to create a new run with the current scorers and the saved outputs. Use **--fresh** to bypass the response cache or **--repeat 3** to execute three fresh samples and report variance and unstable case IDs.

## Design

~~~mermaid
flowchart TD
  A[Validate and hash the dataset] --> B[Run a target on each input]
  B --> C[Score the returned output]
  C --> D[(SQLite history)]
  D --> E[Compare runs and check thresholds]
  E --> F[HTML report]
  E --> G[CI job summary]
~~~

- **Scoring is deterministic.** Pure functions return component scores and specific reasons. Neither network access nor elapsed time affects the grades.
- **Retain the evidence.** SQLite stores each input snapshot, raw output, score and reason. One transaction writes the batch after execution. A process crash before commit loses that batch. Per-case errors survive as failed rows.
- **Keep comparisons compatible.** Each run carries the dataset version, canonical hash, config, weights, timestamps and Git revision when available. Comparisons reject different snapshots or weights. Rescore both sides when changing the scoring rules.
- **Swap the target.** An async callable receives only case input. Local retrieval and an [HTTP adapter](docs/targets.md) use the same result contract. The recorded runs exercise deterministic rules. No hosted model produced these scores.
- **Review the thresholds.** [Gate policy](config/gates.yaml) and [weights](config/weights.yaml) live with the code. A component decline takes precedence over an improvement elsewhere on the same case. A critical decline can block an otherwise better candidate.

The static export reads compatible runs from SQLite at generation time. It contains every compatible pair, so export from a small experiment database. For simultaneous writers, move the store to Postgres, keep the run and case keys, and serve read-only queries instead of precomputing every pair.

## What can go wrong

| Failure | How to catch or limit it | Evidence |
|---|---|---|
| An average hides a weak category | Gate exact accuracy per category | Run 3 and test_category_hidden |
| A critical case gets worse during an overall gain | Check component declines on critical cases | test_no_average_override |
| A citation mentions an unknown ID | Separate presence from ID validity | test_unknown |
| A relevant citation hides an unsupported answer | Check expected action and exact cards | S18 and S28 in run 3 |
| A test changes to fit the implementation | Require a version increase and change note on pull requests | demo/check_dataset.py and tests/test_review.py |
| A judge rewards writing style | Use structured checks only in this release | No judge calls or judge-dependent gates |
| A hosted result changes between samples | Repeat without caching and inspect unstable IDs | test_variance checks the deterministic control |
| Retries overspend a budget | Reserve the maximum for every uncached attempt before execution | test_budget and test_cache |
| An endpoint times out or echoes its key | Record a sanitized failure and fail the error check | test_timeout and test_http |

[GitHub Actions](.github/workflows/ci.yml) replays the original local choices as the reference, runs the current planner and appends the gate summary to the job. The replay reconstructs cards from the bundled registry. Golden tests also check both real planners against every archived row. The workflow verifies that the deliberately bad change exits 1. A gate exits 0 on pass, 1 on regression and 2 for invalid inputs or usage.

## Limits and next experiments

One case moves overall exact accuracy by 1/30, about 3.33 percentage points. One missing-evidence case moves that category by 1/2, or 50 points. The planner developer saw these cases. No representative taxpayer sample or independent generalization study was conducted. This is a software evaluation fixture. Its source cards are a frozen snapshot and should not be used for individual tax decisions.

Next, have an independent reviewer write and freeze unseen questions before tuning. Then apply the same harness to a second domain, such as a synthetic employee handbook. A future model judge would need an anchored rubric, fixed prompt and model versions, human calibration and a cost report. Keep it separate from deterministic release checks.
