"""A transparent, small-domain planner. Its inputs never include the answer key."""

import re

# Recognize the question being asked, rather than treating every word in the
# fictional facts as a request. Multiple matches support multi-part questions.
INTENTS = {
    "match": r"\bwhy\b.*\b(flag|compare|difference|mismatch)\b",
    "proposal": r"\b(bill|invoice|demand)\b",
    "outcome": r"\b(increase|unchanged|decrease|affect)\b.*|\btax effect\b",
    "date": r"\b(deadline|which date|when to reply)\b",
    "more_time": r"\b(more time|extension|longer to respond)\b",
    "no_form": r"\b(missing|without a form|no response form)\b",
    "joint": r"\b(sign|signatures|spouses)\b",
    "dispute": r"\b(disagree|challenge|dispute|contest)\b",
    "methods": r"\b(methods|ways|channels|how to send)\b",
    "format": r"\b(file (formats?|types?)|scans?|jpg|png|pdf)\b",
    "authorize": r"\b(authorize|permission|discuss)\b",
    "summary": r"\b(summary|phone|number for help|first page)\b",
    "no_reply": r"\b(ignores?|unresolved|never responds?)\b",
    "compare": r"\b(amounts|figures)\b.*\b(compare|shown|listed|payer)\b",
    "interest": r"\b(interest stop|interest accrue|accruing)\b",
    "plan": r"\b(payment plan|installments?)\b",
    "plan_form": r"\b(applying|plan)\b.*\bform\b",
    "paid": r"\b(after payment|paid online|paying online)\b",
}


def applicable(facts):
    """Avoid reversing the conditions of the two amendment instructions."""
    f = facts.lower()
    allowed = set(INTENTS)
    if re.search(r"\b(no other|nothing else)\b", f):
        allowed.add("no_amend")
    elif re.search(r"\b(additional|extra|other unreported)\b", f):
        allowed.add("amend")
    if not re.search(r"\b(agree|agrees|correct)\b", f):
        allowed -= {"amend", "no_amend", "plan", "plan_form", "joint", "paid"}
    if "joint" not in f:
        allowed.discard("joint")
    if "paid online" not in f:
        allowed.discard("paid")
    if "no response form" not in f:
        allowed.discard("no_form")
    else:
        allowed -= {"paid", "joint", "amend", "dispute", "plan_form", "authorize"}
    return allowed


def local_plan(facts, question, cards, step):
    q = question.lower()
    wants = [key for key, pattern in INTENTS.items() if re.search(pattern, q)]
    if re.search(r"\b(amend|amended|amendment|separate item|1040-x)\b", q):
        options = applicable(facts) & {"amend", "no_amend"}
        if len(options) != 1:
            return {"action": "abstain", "ids": [], "query": ""}
        wants.extend(options)
    available = {card["id"] for card in cards}
    missing = [key for key in wants if key not in available]
    if missing and step == 1:
        # These are search terms, not evidence. The index must find the card.
        query = " ".join(key.replace("_", " ") for key in missing)
        return {"action": "search", "ids": [], "query": query}
    if not wants or missing:
        return {"action": "abstain", "ids": [], "query": ""}
    return {"action": "answer", "ids": wants, "query": ""}
