# Verification record

Recorded December 19, 2026 using Python 3.12.16 on Linux. The sample database uses local build commit 67a582a93c2ac379265305999d6c9b0e6d3aa23a. This local build revision identifies the original recorded runs. GitHub uploads can have different commit IDs. See the Actions tab for hosted checks.

## What was checked

| Check | Observed result |
|---|---|
| Fresh clone and new virtual environment | bash demo.command installed the project, ran 88 passing pytest tests and created the expected three runs |
| Source parity | All 30 input objects and their expected actions and evidence IDs matched the saved original CP2000 Lab files |
| Golden rows | Both planners matched the archived action, ordered card IDs, exact flag and cited count on every case |
| First result to constrained planner | Gate exit 0, ten improved cases, 20 unchanged |
| Constrained to weakened planner | Gate exit 1, S18 and S28 regressed, 28 unchanged |
| Invalid run ID | Gate exit 2 in CLI tests |
| CI reference rehearsal | Replayed the original local choices against the constrained planner with zero deltas. Substituting the weakened target failed with both named cases. |
| SQLite integrity | PRAGMA integrity_check returned ok. Three runs, 90 case results, 450 individual component scores. |
| Chromium and axe | Eight checks passed covering comparison, improvement, raw evidence, history, detail and three mobile states. No automated axe violations in the tested views. |
| HTTP | Mocked successful responses, usage and credential-echo rejection. No live paid calls. |

The dashboard was exercised at 1280 × 960 and 390 × 844 using Playwright. A mobile viewport is a simulation. Native Safari, a physical iPhone and macOS have not been tested. Automated checks do not establish full accessibility.

## Stored evidence

Open demo/recorded/index.html or inspect demo/recorded/runs.sqlite. The JSON snapshot hash is 8bd92f4d8d35bf184106449c4332e86588fc91d076f6cf32549e095318dd7121. The README screenshots were taken from this report. The source commit predates documentation and generated outputs.

| ID | Target | Exact | Claims cited | p50 / p95 ms | Reported API cost |
|---|---|---|---|---|---|
| 1 | first-result-baseline | 20/30 | 26/26 | 0.060 / 0.176 | $0 |
| 2 | local-planner | 30/30 | 31/31 | 0.071 / 0.116 | $0 |
| 3 | weakened-planner | 28/30 | 33/33 | 0.070 / 0.111 | $0 |

Times vary by machine. Inspect scores directly from the project root using a SQLite client.

~~~sql
SELECT run_id, sum(passed) AS correct, count(*) AS cases
FROM scores WHERE scorer = 'exact' GROUP BY run_id;

SELECT case_id, reason FROM scores
WHERE run_id = 3 AND scorer = 'exact' AND passed = 0;

SELECT run_id, sum(json_extract(details, '$.counts.cited')) AS cited,
       sum(json_extract(details, '$.counts.claims')) AS claims
FROM case_results GROUP BY run_id;
~~~

## Repeat the checks

With an activated project environment, run these commands from the repository root. Choose a new directory for subsequent seeds.

~~~bash
python -m pytest -q
python demo/seed_demo.py --out build/verification
python -m pip install -e '.[browser]'
python -m playwright install chromium
python demo/check_browser.py build/verification/index.html
~~~

Use the optional --screenshots flag to update the README images intentionally. CHROMIUM may point to an existing compatible browser executable.

## Public demo

[Open the recorded comparison](https://llm-eval-harness.dyedtarragon512.chatgpt.site). The site serves the generated HTML. Run the CLI locally for new evaluations.
