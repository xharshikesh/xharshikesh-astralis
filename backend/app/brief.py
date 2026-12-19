"""Step 4: merge the AI and the rule engine, compare with the checklist, rank the gaps.

`build_brief` is a pure function: same messages + same AI answer + same typed answers
= same brief, every time. That is what makes the brief testable and diff-able.
"""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from . import rules
from .verify import looks_like_injection, normalise, sort_requirements

ENGINE_VERSION = "scopeline-3.0"
FOLDER = Path(__file__).parent / "checklists"
GUESS_TOPIC = {"devices": re.compile(r"mobile|phone|responsive|device"), "language": re.compile(r"english|hindi|language")}
ENTITY_ONLY = {"budget", "deadline"}  # decided by plain code, never by the AI
CREDIT = {"answered": 1.0, "assumed": 0.6, "partial": 0.5, "missing": 0.0}

# Follow-up questions for budget and date answers that are only half given.
SMART = {
    "deadline": {
        "event": ("You said “{quote}”. What exact date is that?", "Aapne kaha “{quote}”. Exact date kya hai?"),
        "event_date": ("Is “{quote}” the day of the event? By what date must the site be live before it?",
                       "Kya “{quote}” event ka din hai? Usse pehle website kis date tak live honi chahiye?"),
        "unclear_date": ("You mentioned “{quote}”. Is that the date the site must be live?",
                         "Aapne “{quote}” kaha. Kya website isi date tak live honi chahiye?"),
        "relative": ("You said “{quote}”. Which calendar date should it be live by?",
                     "Aapne kaha “{quote}”. Kis calendar date tak live honi chahiye?"),
        "urgent": ("You said “{quote}”. By what exact date do you need it live?",
                   "Aapne kaha “{quote}”. Exact kis date tak live chahiye?"),
    },
    "budget": {
        "no_currency": ("You mentioned “{quote}”. Is that in rupees (or another currency), and does it include domain and hosting?",
                        "Aapne “{quote}” kaha. Kya ye rupees mein hai, aur kya usme domain aur hosting included hai?"),
        "vague": ("You said “{quote}”. Even a rough range helps. What range are you comfortable with, and in which currency?",
                  "Aapne kaha “{quote}”. Ek rough range bhi kaafi hai. Kitna budget theek rahega, aur kis currency mein?"),
    },
}
NOTE_TEXT = {
    "no_currency": "Amount given, currency not stated",
    "vague": "Client has not fixed this yet",
    "event": "Tied to an event, but no date given",
    "event_date": "An event date is given, but not the launch date",
    "unclear_date": "A date is mentioned, but it is unclear what it is for",
    "relative": "A time frame is given, but no calendar date",
    "urgent": "Urgency is stated, but no date",
    "assumption_rejected": "The client said the usual assumption is wrong",
}


def load_checklist(project_type: str):
    return json.loads((FOLDER / f"{project_type}.json").read_text(encoding="utf-8"))


def short_id(prefix, text):
    return prefix + hashlib.sha1(normalise(text).encode()).hexdigest()[:8]


def _overlap(a, b):
    x, y = a.get("evidence"), b.get("evidence")
    return bool(x and y and x["message"] == y["message"] and x["start"] < y["end"] and y["start"] < x["end"])


def _same_sentence(a, b):
    x, y = a.get("evidence"), b.get("evidence")
    return bool(x and y and x["message"] == y["message"] and x["s_start"] == y["s_start"])


def _merge_rules(ai_items, rule_items, ai_used):
    """Rule-engine finds join the AI's. Same finding twice = '2 checks'. Returns (items, agreed).

    A rule finding is only compared with the AI's items, never with other rule findings.
    """
    items, agreed = list(ai_items), 0
    answered = {c for i in items for c in i["covers"]}
    for r in rule_items:
        twin = next((a for a in ai_items if _overlap(a, r) or (_same_sentence(a, r) and set(a["covers"]) & set(r["covers"]))), None)
        if twin:
            if "rules" not in twin["source"]:
                twin["source"] = [*twin["source"], "rules"]
                agreed += 1
        elif not ai_used or (set(r["covers"]) - answered):
            items.append(r)
            answered |= set(r["covers"])
    return items, agreed


def _when(stamp=None):
    return stamp or datetime.now(timezone.utc).isoformat(timespec="seconds")


def build_brief(extraction, messages, project_type, answers=None, decisions=None, ai_used=False, ai_note="", mode=None):
    checklist = load_checklist(project_type)
    by_id = {c["id"]: c for c in checklist}
    ids = set(by_id)
    answers, decisions = answers or {}, decisions or {}
    hinglish = rules.looks_hinglish(messages)

    # ---- A. what the AI claimed, after code has proved or demoted each claim -----------
    ai_conf = ai_excl = ai_assumed = []
    if extraction is not None:
        ai_conf, ai_excl, ai_assumed = sort_requirements(extraction.requirements, messages, "ai")
        for item in ai_conf + ai_excl:  # budget and date are decided by code only
            item["covers"] = [c for c in item["covers"] if c not in ENTITY_ONLY]
            item["partial"] = [c for c in item["partial"] if c not in ENTITY_ONLY]
    # ---- B. what the rule engine found on its own --------------------------------------
    rule_conf, rule_excl, rule_assumed = sort_requirements(rules.keyword_hits(messages, ids), messages, "rules")
    status, conflicts, entity_items = rules.resolve(messages)

    # an AI line that only repeats a budget/date the code already found is folded into it
    def not_entity_twin(a):
        twin = next((e for e in entity_items if _overlap(a, e)), None)
        if twin and not a["covers"] and not a["partial"]:
            if "ai" not in twin["source"]:
                twin["source"] = ["ai", *twin["source"]]
            return False
        return True

    ai_conf = [a for a in ai_conf if not_entity_twin(a)]
    confirmed, agreed = _merge_rules(ai_conf, rule_conf, ai_used)
    excluded, agreed_x = _merge_rules(ai_excl, rule_excl, ai_used)
    confirmed = sorted(confirmed + entity_items, key=lambda i: (i["evidence"]["message"], i["evidence"]["start"]))
    excluded.sort(key=lambda i: (i["evidence"]["message"], i["evidence"]["start"]))

    assumed = list(ai_assumed) + ([] if ai_used else rule_assumed)
    if extraction is not None:
        for guess in extraction.assumptions:
            assumed.append({"text": guess.text, "quote": "", "evidence": None, "kind": "guess", "source": ["ai"],
                            "reason": "Common for this kind of project", "covers": [], "partial": []})

    # ---- C. typed answers close questions (plain code, no AI) ---------------------------
    answer_items = []
    for cid, a in answers.items():
        if cid in by_id:
            answer_items.append({"text": f"{by_id[cid]['label']}: {a['text']}", "quote": a["text"], "evidence": None,
                                 "sentence": "", "covers": [cid], "partial": [], "done_when": "", "kind": "answer",
                                 "source": [f"answer:{a['by']}"], "answer": {"by": a["by"], "at": a["at"]}, "polarity": "include"})
    confirmed += answer_items

    # ---- D. coverage: answered / assumed / partial / missing ----------------------------
    state, notes, quotes = {}, {}, {}
    for item in confirmed + excluded:
        for cid in item["covers"]:
            state[cid] = "answered"
    for cid, st in status.items():
        if cid in ids and state.get(cid) != "answered":
            state[cid] = st["state"]
            notes[cid], quotes[cid] = st.get("note"), st.get("quote", "")
    for item in confirmed:
        for cid in item["partial"]:
            if cid in ids and cid not in state:
                state[cid], quotes[cid] = "partial", item["quote"]

    for cid, c in by_id.items():  # usual-case assumptions for low-risk gaps
        if cid in state or not c.get("assume"):
            continue
        if c.get("assume_when") == "english" and hinglish:
            continue
        topic = GUESS_TOPIC.get(cid)
        twin = next((g for g in assumed if g["kind"] == "guess" and topic and topic.search(g["text"].lower())), None)
        if twin:  # the AI already proposed this one: link it instead of adding a duplicate
            twin["for"] = cid
            continue
        assumed.append({"text": c["assume"], "quote": "", "evidence": None, "kind": "default", "source": ["rules"],
                        "reason": "Usual for this kind of project", "covers": [], "partial": [], "for": cid})
    unique, seen = [], set()
    for item in assumed:
        if normalise(item["text"]) not in seen:
            seen.add(normalise(item["text"]))
            unique.append(item)
    assumed = unique
    for item in assumed:
        item["id"] = short_id("a_", item["text"])
        d = decisions.get(item["id"])
        item["decision"] = d
        cid = item.get("for")
        if cid:
            if d and d["state"] == "approved":
                state[cid] = "answered"
            elif d and d["state"] == "rejected":
                state[cid], notes[cid] = "missing", "assumption_rejected"
                quotes[cid] = d.get("comment", "")
            else:
                state[cid] = "assumed"

    # ---- E. the open-questions list, highest impact first -------------------------------
    missing = []
    for c in sorted(checklist, key=lambda c: -c["priority"]):
        st = state.get(c["id"], "missing")
        if st in ("answered", "assumed"):
            continue
        q, q_hi, quote = c["question"], c["question_hi"], quotes.get(c["id"], "")
        note = notes.get(c["id"])
        if st == "partial":
            en_hi = SMART.get(c["id"], {}).get(note)
            if en_hi:
                q, q_hi = en_hi
            elif c.get("partial"):
                q, q_hi = c["partial"], c["partial_hi"]
            q, q_hi = q.replace("{quote}", quote), q_hi.replace("{quote}", quote)
        missing.append({"id": c["id"], "label": c["label"], "priority": c["priority"], "status": st,
                        "impacts": c["impacts"], "why": c["why"], "question": q, "question_hi": q_hi,
                        "note": NOTE_TEXT.get(note, ""), "quote": quote})

    # ---- F. readiness ---------------------------------------------------------------------
    total = sum(c["priority"] for c in checklist)
    score = round(100 * sum(c["priority"] * CREDIT[state.get(c["id"], "missing")] for c in checklist) / total)
    blockers = [m for m in missing if m["priority"] >= 9]
    rejected = [a for a in assumed if a.get("decision") and a["decision"]["state"] == "rejected"]
    if any(b["status"] == "missing" for b in blockers) or rejected:
        band, label = "not_ready", "Don’t quote yet"
    elif blockers or score < 80 or conflicts:
        band, label = "rough", "Rough estimate only"
    else:
        band, label = "ready", "Ready to quote"
    reasons = []
    if blockers:
        reasons.append(f"{len(blockers)} high-impact detail(s) not settled: " + ", ".join(b["label"].lower() for b in blockers))
    if conflicts:
        reasons.append("The client changed their mind on " + " and ".join(sorted({c['kind'] for c in conflicts})))
    if rejected:
        reasons.append(f"{len(rejected)} assumption(s) rejected by the client")
    readiness = {"score": score, "band": band, "label": label, "reasons": reasons,
                 "blockers": [b["id"] for b in blockers]}

    # ---- G. definition of done, each line traceable ------------------------------------
    done = [{"text": i["done_when"] or f"Delivered as agreed: {i['text']}", "from": "client", "ref": i["quote"]}
            for i in confirmed if i["kind"] != "answer"]
    done += [{"text": f"Delivered as agreed. {i['text']}", "from": "answer", "ref": i["quote"]} for i in answer_items]
    done += [{"text": f"Works as assumed: {a['text']}", "from": "assumption", "ref": a["text"]}
             for a in assumed if a.get("decision") and a["decision"]["state"] == "approved"]
    done += [{"text": c["done"], "from": "standard", "ref": c["label"]} for c in checklist if c.get("done")]

    # ---- H. ids, audit, assembly ----------------------------------------------------------
    for prefix, group in (("c", confirmed), ("x", excluded)):
        for n, item in enumerate(group, 1):
            item["id"] = f"{prefix}{n}"
    blocked = [{"text": a["text"], "claimed_quote": a.get("claimed_quote", ""), "kind": a["kind"], "reason": a["reason"]}
               for a in ai_assumed]
    ai_total = (len(extraction.requirements) if extraction is not None else 0)
    audit = {
        "mode": mode or ("ai+rules" if ai_used else "rules"), "ai_note": ai_note,
        "proposed": ai_total, "verified": ai_total - len(ai_assumed), "blocked": blocked,
        "agreed": agreed + agreed_x, "rule_found": len(rule_conf) + len(rule_excl) + len(entity_items),
        "injection": looks_like_injection(messages), "guesses": len(extraction.assumptions) if extraction is not None else 0,
    }
    first = next((i["text"] for i in confirmed if i["kind"] != "answer"), "")
    title = first or " ".join(messages[0].split()[:7])
    return {
        "schema": 3, "project_type": project_type, "title": title[:80], "messages": messages, "hinglish": hinglish,
        "confirmed": confirmed, "excluded": excluded, "assumed": assumed, "missing": missing,
        "questions": [m["question"] for m in missing], "conflicts": conflicts,
        "coverage": {c["id"]: state.get(c["id"], "missing") for c in checklist},
        "readiness": readiness, "done": done, "audit": audit,
    }
