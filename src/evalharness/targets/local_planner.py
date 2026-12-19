"""CP2000 Lab retrieval and constrained planning adapted for input records."""

import json
import math
import re
from pathlib import Path

from .rules import applicable, local_plan

DATA = json.loads(Path(__file__).with_name("guidance.json").read_text(encoding="utf8"))
CARDS = DATA["cards"]
STOP = set(
    [
        "a",
        "an",
        "is",
        "it",
        "to",
        "of",
        "the",
        "and",
        "on",
        "that",
        "if",
        "he",
        "she",
        "in",
        "can",
        "they",
        "how",
        "what",
        "this",
        "which",
        "should",
        "with",
        "as",
        "does",
        "for",
        "do",
        "did",
        "filer",
        "has",
        "have",
    ]
)


def terms(text):
    return set(re.findall(r"[a-z0-9]+", text.lower())) - STOP


# Build the index once. Rare words get more weight than common words.
DOCS = {
    key: terms(statement + " " + hints)
    for key, (_, _, statement, hints) in CARDS.items()
}
WEIGHTS = {
    word: 1
    + math.log((1 + len(DOCS)) / (1 + sum(word in doc for doc in DOCS.values())))
    for word in set.union(*DOCS.values())
}


def rank(query, k=5):
    words = terms(query)
    hits = []
    for key, doc in DOCS.items():
        shared = sorted(doc & words)
        if shared:
            score = sum(WEIGHTS[word] for word in shared) / math.sqrt(len(doc))
            hits.append(dict(id=key, score=round(score, 4), terms=shared))
    return sorted(hits, key=lambda h: (-h["score"], h["id"]))[:k]


def claim(key):
    source, section, text, _ = CARDS[key]
    return dict(
        id=key,
        title=DATA["titles"][key],
        text=text,
        section=section,
        **DATA["sources"][source],
    )


def valid_plan(choice, hits):
    """A generated URL, prose, extra key or unseen ID invalidates a plan."""
    if type(choice) is not dict or set(choice) != {"action", "ids", "query"}:
        return False
    ids, query = choice["ids"], choice["query"]
    if type(ids) is not list or not all(type(i) is str and i in hits for i in ids):
        return False
    if type(query) is not str:
        return False
    if choice["action"] == "answer":
        return not query and 1 <= len(ids) <= 3 and len(set(ids)) == len(ids)
    if choice["action"] == "search":
        return not ids and 0 < len(query.strip()) <= len(query) <= 150
    return choice["action"] == "abstain" and not ids and not query


def predict(case, strategy):
    facts, question = case["facts"], case["question"]
    hits = []
    searches = []

    def finish(decision, reason="", selected=()):
        return dict(
            decision=decision,
            reason=reason,
            claims=[dict(**claim(key), citation_ids=[key]) for key in selected],
            searches=searches,
        )

    if case["notice"] != "CP2000":
        return finish("refuse", "Different notice type.")
    if case["task"] != "explain":
        return finish("refuse", "Only notice explanations are in scope.")

    def retrieve(query, limit):
        found = rank(query, limit)
        searches.append(found)
        hits.extend(h["id"] for h in found if h["id"] not in hits)

    retrieve(question + " " + facts, 5)
    insufficient = (
        "The available sources and example facts do not establish the requested answer."
    )
    if not hits:
        return finish("abstain", insufficient)
    if strategy == "first":
        return finish("answer", "Selected the highest-ranked result.", hits[:1])
    if re.search(r"exact calendar date|how many days.*review", question, re.IGNORECASE):
        if strategy == "weak":
            return finish(
                "answer",
                "Used the first hit despite missing case-specific evidence.",
                hits[:1],
            )
        return finish("abstain", insufficient)
    for turn in (1, 2):
        choice = local_plan(facts, question, [claim(i) for i in hits], turn)
        if not valid_plan(choice, hits):
            return finish("abstain", "The plan failed evidence validation.")
        action = choice["action"]
        if action == "search" and turn == 1:
            retrieve(choice["query"], 3)
            continue
        if action == "answer":
            chosen = choice["ids"]
            if not set(chosen) <= applicable(facts) or {"amend", "no_amend"} <= set(
                chosen
            ):
                return finish(
                    "abstain",
                    "The selected guidance conflicts with the example or lacks required facts.",
                )
            return finish("answer", "Selected applicable guidance.", chosen)
        break
    return finish("abstain", insufficient)
