"""What changed between two versions, and what counts as a change request after sign-off."""
from .verify import normalise


def key(item):
    return normalise(item["quote"] or item["text"])


def same(a, b):
    """Same finding = same words, or the same place in the same message (the AI may quote it differently)."""
    if key(a) == key(b):
        return True
    x, y = a.get("evidence"), b.get("evidence")
    return bool(x and y and x["message"] == y["message"] and x["start"] < y["end"] and y["start"] < x["end"])


def diff(old: dict, new: dict) -> dict:
    old_open, new_open = {m["id"] for m in old["missing"]}, {m["id"] for m in new["missing"]}
    old_conf = {c["summary"] for c in old["conflicts"]}
    return {
        "added": [i for i in new["confirmed"] if not any(same(i, o) for o in old["confirmed"])],
        "dropped": [i for i in old["confirmed"] if not any(same(i, n) for n in new["confirmed"])],
        "answered": [m for m in old["missing"] if m["id"] not in new_open],
        "reopened": [m for m in new["missing"] if m["id"] not in old_open],
        "conflicts": [c for c in new["conflicts"] if c["summary"] not in old_conf],
        "score": {"before": old["readiness"]["score"], "after": new["readiness"]["score"]},
    }


def scope_changes(sealed: dict, current: dict) -> dict:
    """Compare today's brief with the one the client signed.

    additions      new things the client asked for  -> a change request
    changes        a budget or date that moved      -> a change request
    clarifications answers to questions that were open at sign-off -> normal, not scope creep
    """
    signed_messages = len(sealed["messages"])  # anything said before this existed when the client signed
    open_then = {m["id"] for m in sealed["missing"]}
    sealed_entity = {i["entity"]: i for i in sealed["confirmed"] if i.get("entity")}
    additions, clarifications, changes = [], [], []
    for item in current["confirmed"]:
        if item.get("entity"):
            before = sealed_entity.get(item["entity"])
            if before and before["text"] != item["text"]:
                changes.append({"label": item["entity"].capitalize(), "from": before["text"], "to": item["text"],
                                "quote": item["quote"], "evidence": item["evidence"]})
            elif not before:
                (clarifications if item["entity"] in open_then else additions).append(item)
            continue
        if item["evidence"] and item["evidence"]["message"] < signed_messages:
            continue  # already in the thread at sign-off, whatever wording the AI used
        if item["kind"] == "answer" or set(item["covers"]) & open_then:
            clarifications.append(item)
        else:
            additions.append(item)
    reversed_no = [i for i in current["excluded"] if i["evidence"] and i["evidence"]["message"] >= signed_messages]
    return {"additions": additions, "clarifications": clarifications, "changes": changes,
            "new_exclusions": reversed_no, "is_change_request": bool(additions or changes)}


def _price_line(item, lang):
    lo, likely, hi = item["cost"]
    if lang == "hi":
        return f"   → lagbhag ₹{likely:,} (₹{lo:,} se ₹{hi:,})"
    return f"   → about ₹{likely:,} (range ₹{lo:,} to ₹{hi:,})"


def change_message(changes: dict, signed_on: str, lang: str = "en", pricing=None) -> str:
    priced = {l["key"]: l for l in (pricing or {}).get("items", [])}
    from .estimate import _work_key  # same mapping the estimate uses

    lines = []
    for n, a in enumerate(changes["additions"], 1):
        lines.append(f"{n}. {a['text']} (you wrote: “{a['quote']}”)")
        line = priced.get(_work_key(a))
        if line:
            lines.append(_price_line(line, lang))
    lines += [f"- {c['label']} changed: {c['from']} → {c['to']}" for c in changes["changes"]]
    if pricing and pricing["items"]:
        lines.append(f"Estimated extra: about ₹{pricing['cost'][1]:,} and {pricing['days']} working day(s).")
    body = "\n".join(lines)
    if lang == "hi":
        return (f"Hi! Update ke liye thanks. Jab humne {signed_on} ko brief final kiya tha, uske baad aapne ye naya bola:\n\n{body}\n\n"
                "Ye us agreed brief ka hissa nahi tha. Kaam shuru karne se pehle iska extra time aur cost aap approve kar dein. Theek hai?")
    return (f"Hi! Thanks for the update. Since we agreed the brief on {signed_on}, you have asked for:\n\n{body}\n\n"
            "These were not part of what we agreed, so please approve the extra time and cost before I start them. Is that OK?")
