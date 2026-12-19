"""The flight recorder: every action the agent takes is chained to the one before it with SHA-256.

Change any event later and every hash after it stops matching. Anyone can re-check the chain
(the Agent tab does it in the browser). Events only hold whole numbers and text, so the same
JSON gives the same hash in Python and in JavaScript.
"""
import hashlib
import json
from datetime import datetime, timezone

MAX_EVENTS = 1500


def _clean(value):
    """Floats are written differently by different languages. Keep only ints and text."""
    if isinstance(value, bool) or value is None or isinstance(value, (int, str)):
        return value
    if isinstance(value, float):
        return int(value) if value == int(value) else f"{value:.2f}"
    if isinstance(value, dict):
        return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    return str(value)


def digest(previous: str, core: dict) -> str:
    text = json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256((previous + "\n" + text).encode("utf-8")).hexdigest()


def append(project, tool, summary, *, by="agent", ok=True, ms=0, version=None):
    chain = project.setdefault("trace", [])
    if len(chain) >= MAX_EVENTS:
        return None
    previous = chain[-1]["hash"] if chain else ""
    core = {"n": len(chain) + 1, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "by": by,
            "tool": tool, "ok": bool(ok), "ms": int(ms), "version": version, "summary": _clean(summary)}
    event = {**core, "prev": previous, "hash": digest(previous, core)}
    chain.append(event)
    return event


def verify(chain, upto=None) -> dict:
    """Recompute every hash. upto = only the first N events (what existed when something was signed)."""
    events = chain if upto is None else chain[:upto]
    previous = ""
    for index, event in enumerate(events):
        core = {k: v for k, v in event.items() if k not in ("prev", "hash")}
        if event.get("prev") != previous or digest(previous, core) != event.get("hash"):
            return {"ok": False, "events": len(events), "head": previous, "broken_at": index + 1}
        previous = event["hash"]
    return {"ok": True, "events": len(events), "head": previous, "broken_at": None}
