"""Each completed run, including its case errors, is one atomic insert."""

import json
import sqlite3

from .dataset import encode

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
 id INTEGER PRIMARY KEY, dataset TEXT, version TEXT, dataset_hash TEXT,
 target TEXT, config_hash TEXT, started TEXT, status TEXT, cost REAL, metadata TEXT, snapshot TEXT);
CREATE TABLE IF NOT EXISTS case_results (
 run_id INTEGER REFERENCES runs, case_id TEXT, category TEXT, raw TEXT,
 latency_ms REAL, tokens_in INTEGER, tokens_out INTEGER, cost REAL, error TEXT,
 details TEXT, PRIMARY KEY(run_id,case_id));
CREATE TABLE IF NOT EXISTS scores (
 run_id INTEGER, case_id TEXT, scorer TEXT, score REAL, passed INTEGER, reason TEXT,
 PRIMARY KEY(run_id,case_id,scorer), FOREIGN KEY(run_id,case_id) REFERENCES case_results);
CREATE INDEX IF NOT EXISTS cache_lookup ON runs(dataset_hash,config_hash,id);
"""


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def save(self, meta, ds, rows):
        with self.db as db:
            rid = db.execute(
                "INSERT INTO runs VALUES(NULL,?,?,?,?,?,?,?,?,?,?)",
                (
                    meta["dataset"],
                    meta["version"],
                    meta["dataset_hash"],
                    meta["target"],
                    meta["config_hash"],
                    meta["started"],
                    meta["status"],
                    meta["summary"]["cost"],
                    encode(meta),
                    encode(ds),
                ),
            ).lastrowid
            for row in rows:
                r = row.copy()
                scores = r.pop("scores")
                reasons = r.pop("reasons")
                output = encode(r.pop("raw"))
                db.execute(
                    "INSERT INTO case_results VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (
                        rid,
                        r["id"],
                        r["category"],
                        output,
                        r["latency_ms"],
                        r["tokens_in"],
                        r["tokens_out"],
                        r["cost"],
                        r["error"],
                        encode(r),
                    ),
                )
                db.executemany(
                    "INSERT INTO scores VALUES(?,?,?,?,?,?)",
                    [
                        (rid, r["id"], k, v, int(v == 1), reasons[k])
                        for k, v in scores.items()
                    ],
                )
        return dict(meta, id=rid)

    def list(self, dataset=None):
        return [
            dict(json.loads(m), id=i)
            for i, m in self.db.execute(
                "SELECT id,metadata FROM runs WHERE dataset=? OR ? IS NULL ORDER BY id DESC",
                (dataset, dataset),
            )
        ]

    def get(self, rid):
        result = self.db.execute(
            "SELECT metadata,snapshot FROM runs WHERE id=?", (rid,)
        ).fetchone()
        if result is None:
            raise ValueError(f"Unknown run {rid}")
        rows = {
            cid: dict(json.loads(d), raw=json.loads(raw), scores={}, reasons={})
            for cid, d, raw in self.db.execute(
                "SELECT case_id,details,raw FROM case_results WHERE run_id=? ORDER BY case_id",
                (rid,),
            )
        }
        for cid, k, v, reason in self.db.execute(
            "SELECT case_id,scorer,score,reason FROM scores WHERE run_id=?", (rid,)
        ):
            rows[cid]["scores"][k] = v
            rows[cid]["reasons"][k] = reason
        return dict(
            json.loads(result[0]),
            id=rid,
            snapshot=json.loads(result[1]),
            rows=list(rows.values()),
        )

    def cached(self, dh, ch):
        query = """SELECT case_id,raw FROM runs JOIN case_results ON run_id=id
          WHERE dataset_hash=? AND config_hash=? AND error IS NULL ORDER BY id"""
        return {k: json.loads(out) for k, out in self.db.execute(query, (dh, ch))}
