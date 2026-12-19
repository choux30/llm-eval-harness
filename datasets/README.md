# Dataset contract

The first import uses the saved portfolio snapshot of [CP2000 Lab at 6987044](https://github.com/choux30/cp2000-lab/tree/69870445e6251b38d4e466b2e4feb7e06ef7e2e9), dated December 19, 2026 for this import. The source package identifies that public commit. The dataset includes SHA-256 hashes of the exact inputs used. The later experimental reference upgrade was excluded to preserve the original benchmark.

The 30 scenario objects and their IDs are unchanged. The source key supplies the expected action and evidence IDs. The original key has no critical flags. This harness marks all six required abstentions or refusals critical. S18 and S28 lack evidence. S11, S12, S29 and S30 are outside scope. This policy needs owner review.

| Original status | Action | Category | Count | Critical |
|---|---|---|---:|---|
| answered | answer | answerable | 24 | No |
| abstain | abstain | missing-evidence | 2 | Yes |
| out_of_scope | refuse | outside-scope | 4 | Yes |

To rebuild in a working copy from that specific checkout, run the following in the harness root. It replaces the dataset and golden test fixture.

~~~bash
python docs/import_cases.py /path/to/cp2000-lab
~~~

The importer extracts original results separately from the archived baseline and local reports. The local target adapts the original retrieval engine and rules to receive scenario fields directly. Neither production planner reads the key or test fixture.

## Add another dataset

Save a JSON object under datasets with a new name. The executable schema is in src/evalharness/dataset.py. Use only invented examples. A synthetic flag is an assertion by the dataset author and cannot detect personal information.

~~~json
{
  "dataset": "handbook",
  "version": "1.0.0",
  "synthetic": true,
  "source_ids": ["hours"],
  "cases": [
    {
      "id": "H01",
      "category": "answerable",
      "input": {"title": "Office hours", "question": "When does the fictional office open?"},
      "expected": {"decision": "answer", "citation_ids": ["hours"], "must_abstain": false},
      "critical": false
    }
  ]
}
~~~

Use an HTTP adapter for a different domain. Available categories are answerable, missing-evidence and outside-scope. Missing-evidence may also expect request_more_evidence. Only answer cases may require citations. Assign IDs once and preserve retired records with deprecated set to true. Keep the flags under review. When content changes, increase the three-part version and append an explanation to CHANGELOG.md using the dataset name and new version. Object key ordering and whitespace do not affect hashing. Array order does. Never compare old and new data directly. Run both targets on the same snapshot.
