"""Bounded offline experiment for the Lab's quarterly EPS and sales evidence."""
import argparse
import hashlib
import json
from collections import Counter
from datetime import date
from math import isfinite
from pathlib import Path

MAX_TRIALS = 10


def numeric(value):
    return type(value) in (int, float) and isfinite(value)


def iso_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def dated_claim(evidence, as_of, max_age):
    published = iso_date(evidence.get("published_on"))
    period = iso_date(evidence.get("period_end"))
    return (
        published is not None and period is not None
        and period <= published <= as_of
        and (as_of - period).days <= max_age
    )


def supported(row, rule):
    stock = row["stock"]
    eps, sales = stock.get("eps_growth"), stock.get("sales_growth")
    if eps is None or sales is None:
        return False
    if not rule:
        return True  # Mirrors the Lab's prerequisite for recomputing C.
    if not numeric(eps) or not numeric(sales):
        return False
    evidence = stock.get("quarterly_evidence") or {}
    source = evidence.get("source")
    if not isinstance(source, str) or not source.strip():
        return False
    if not dated_claim(evidence, date.fromisoformat(row["as_of"]), rule["max_age_days"]):
        return False
    if rule["match_values"]:
        return all(
            numeric(evidence.get(field)) and evidence[field] == value
            for field, value in (("eps_growth", eps), ("sales_growth", sales))
        )
    return True


def score(rows, rule):
    counts = Counter(false_accepts=0, false_rejects=0)
    for row in rows:
        prediction = supported(row, rule)
        if prediction and not row["supported"]:
            counts["false_accepts"] += 1
        if not prediction and row["supported"]:
            counts["false_rejects"] += 1
    return dict(counts)


def improves(candidate, incumbent, baseline):
    return (
        candidate["false_accepts"] < incumbent["false_accepts"]
        and candidate["false_rejects"] <= baseline["false_rejects"]
    )


def read_cases(path):
    content = path.read_bytes()
    rows = json.loads(content)
    ids = [row["id"] for row in rows]
    if len(set(ids)) != len(ids) or any(type(row["supported"]) is not bool for row in rows):
        raise ValueError("Expected unique case IDs and Boolean labels")
    if {row["supported"] for row in rows} != {True, False}:
        raise ValueError("Each split needs supported and unsupported claims")
    return rows, hashlib.sha256(content).hexdigest()


def run(development_path, holdout_path, proposals_path):
    development, development_sha = read_cases(development_path)
    proposal_bytes = proposals_path.read_bytes()
    proposals = json.loads(proposal_bytes)
    if not isinstance(proposals, list) or not 1 <= len(proposals) <= MAX_TRIALS:
        raise ValueError(f"Supply between 1 and {MAX_TRIALS} proposals")
    baseline = score(development, {})
    best, winner, trials = baseline, None, []
    for proposal in proposals:
        age = proposal["max_age_days"]
        if (
            type(age) is not int or age <= 0
            or type(proposal["match_values"]) is not bool
            or not isinstance(proposal["hypothesis"], str) or not proposal["hypothesis"].strip()
        ):
            raise ValueError("Each proposal needs a hypothesis, positive age and Boolean match_values")
        counts = score(development, proposal)
        keep = improves(counts, best, baseline)
        trials.append(dict(proposal=proposal, status="keep" if keep else "discard", **counts))
        if keep:
            best, winner = counts, proposal

    # Holdout is loaded only after the winner is selected.
    holdout, holdout_sha = read_cases(holdout_path)
    if {row["id"] for row in development} & {row["id"] for row in holdout}:
        raise ValueError("Development and holdout IDs overlap")
    holdout_baseline = score(holdout, {})
    holdout_winner = score(holdout, winner) if winner else None
    return dict(
        development_sha256=development_sha, holdout_sha256=holdout_sha,
        proposals_sha256=hashlib.sha256(proposal_bytes).hexdigest(),
        development_baseline=baseline, trials=trials, winner=winner,
        holdout_baseline=holdout_baseline, holdout_winner=holdout_winner,
        holdout_passed=holdout_winner is not None
        and improves(holdout_winner, holdout_baseline, holdout_baseline),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development", required=True, type=Path)
    parser.add_argument("--holdout", required=True, type=Path)
    parser.add_argument("--proposals", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.development, args.holdout, args.proposals), indent=2))
