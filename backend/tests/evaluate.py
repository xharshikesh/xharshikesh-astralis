"""Measures the rule engine (NO AI) against 30 hand-labelled messages.

Run:  python -m backend.tests.evaluate

Two numbers matter:
  false closures  a question marked answered when a human says it is NOT (the dangerous mistake). Target 0.
  recall          questions a human says ARE answered that Scopeline also closed.
Labels were written by the developer who built the tool, so Aary should review them (see README).
"""
import json
from pathlib import Path

from backend.app.brief import build_brief

samples = json.loads((Path(__file__).parent / "sample_messages.json").read_text(encoding="utf-8"))


def main(verbose=True):
    false_closed, missed, hit, total_answered, total_open = [], [], 0, 0, 0
    for n, s in enumerate(samples, 1):
        cov = build_brief(None, [s["text"]], s["type"])["coverage"]
        closed = {k for k, v in cov.items() if v == "answered"}
        for cid in s["open"]:
            total_open += 1
            if cid in closed:
                false_closed.append((n, cid))
        for cid in s["answered"]:
            total_answered += 1
            if cid in closed:
                hit += 1
            else:
                missed.append((n, cid))
    if verbose:
        print(f"{len(samples)} messages, rule engine only (no AI)")
        print(f"False closures: {len(false_closed)} of {total_open} questions that should stay open  {false_closed}")
        print(f"Recall: {hit} of {total_answered} answered questions closed ({100 * hit // max(total_answered, 1)}%)")
        print("Missed (safe: they just stay as questions):", missed)
    return false_closed, hit, total_answered


if __name__ == "__main__":
    main()
