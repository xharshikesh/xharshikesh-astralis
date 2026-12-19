"""Throws fake AI answers at the verifier and checks that none reach Confirmed.

Run:  python -m backend.tests.adversarial

Attacks (all seeded, so the numbers repeat):
  invented     a feature the client never mentioned, with a made-up quote
  half-word    a quote cut from inside a longer word ("app" from "happy")
  flipped      the client said no, the fake AI says yes
  hedged       the client said "maybe"/"later", the fake AI says yes
  false-cover  the fake AI claims a budget or launch date is fully answered

The checks below do NOT reuse the verifier's code. They use plain substring tests, so a bug in
the verifier cannot hide itself.
"""
import json
import random
import re
from pathlib import Path

from backend.app import verify
from backend.app.brief import build_brief
from backend.app.models import Extraction

samples = json.loads((Path(__file__).parent / "sample_messages.json").read_text(encoding="utf-8"))
INVENTED = ["free delivery", "live chat", "loyalty points", "dark mode", "ai chatbot", "multi vendor marketplace",
            "video background", "crypto payments", "gift cards", "subscription boxes", "virtual tour", "price comparison",
            "mobile app", "loyalty programme", "two factor login", "inventory sync", "coupon codes", "invoice generator"]
SIMPLE = lambda t: " ".join(t.lower().replace("’", "'").split())  # noqa: E731
DATE = re.compile(r"\d{1,2}(?:st|nd|rd|th)?\s*(?:of\s+)?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)")


def attacks(text, rng):
    low = SIMPLE(text)
    words = [w.strip(".,!?:;") for w in low.split()]
    for phrase in rng.sample(INVENTED, 8):
        if phrase not in low:
            yield "invented", {"text": phrase.title(), "quote": phrase, "covers": ["features"]}
    for w in words:
        if len(w) >= 5:
            cut = rng.randint(1, len(w) - 2)
            part = w[cut:] if rng.random() < 0.5 else w[:-cut]
            if len(part) >= 3 and not re.search(rf"(?<!\w){re.escape(part)}(?!\w)", low):
                yield "half-word", {"text": "Mobile app", "quote": part, "covers": ["features"]}
    sentences = re.split(r"(?<=[.!?])\s+", text)
    for s in sentences:
        ctx_words = SIMPLE(s)
        neg = re.search(r"\b(?:don't|dont|no|not|nahi|without|skip)\s+(?:need\s+|want\s+)?([a-z ]{3,25})", ctx_words)
        if neg:
            target = neg.group(1).strip().split(" ")[0:2]
            quote = " ".join(target)
            if quote and quote in low:
                yield "flipped", {"text": quote.title(), "quote": quote, "covers": ["payments"], "polarity": "include"}
        hedge = re.search(r"\b(?:maybe|not sure|later|shayad)\b\s+(?:add\s+)?(?:a\s+|an\s+)?([a-z]{3,15})", ctx_words)
        if hedge:
            yield "hedged", {"text": hedge.group(1).title(), "quote": hedge.group(1), "covers": ["features"]}
    yield "false-cover", {"text": "Launch date", "quote": words[0] if words else "x", "covers": ["deadline", "budget"]}


def check(brief, text, claim_text, kind):
    low = SIMPLE(text)
    for item in brief["confirmed"] + brief["excluded"]:
        if item["evidence"]:
            ev = item["evidence"]
            if text[ev["start"]:ev["end"]] != item["quote"]:
                return "quote is not a slice of the message"
            if SIMPLE(item["quote"]) not in low:
                return "quote not found by plain substring check"
    texts = [i["text"] for i in brief["confirmed"]]
    if claim_text in texts and kind in ("invented", "half-word", "flipped", "hedged"):
        return f"{kind} claim reached Confirmed"
    if kind == "false-cover" and brief["coverage"]["deadline"] == "answered" and not DATE.search(low):
        return "deadline closed without a date in the message"
    return None


def main(seed=7, verbose=True):
    rng = random.Random(seed)
    total, by_kind, failures = 0, {}, []
    for n, s in enumerate(samples, 1):
        for kind, req in attacks(s["text"], rng):
            req.setdefault("polarity", "include")
            extraction = Extraction.model_validate({"requirements": [req]})
            brief = build_brief(extraction, [s["text"]], s["type"], ai_used=True)
            total += 1
            by_kind[kind] = by_kind.get(kind, 0) + 1
            problem = check(brief, s["text"], req["text"], kind)
            if problem:
                failures.append((n, kind, req, problem))
    if verbose:
        print(f"{total} fake-AI claims across {len(samples)} messages: {by_kind}")
        print(f"Reached Confirmed wrongly: {len(failures)}")
        for f in failures[:10]:
            print("  FAIL", f)
    return total, failures


if __name__ == "__main__":
    main()
