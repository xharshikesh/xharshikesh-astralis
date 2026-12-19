"""Scope to estimate to packages that fit the budget. Plain code and editable numbers, no AI.

Every priced line comes from something the client said (or typed as an answer), and it carries that
quote. A request with no effort rule is listed as "unpriced", never guessed. The hours and rate are
placeholders in ratecard.json: the point is that the math is visible and every line is traceable.
"""
import json
import math
import re
from pathlib import Path

from . import rules

CARD = json.loads((Path(__file__).parent / "ratecard.json").read_text(encoding="utf-8"))
RULE_RE = {key: pattern for key, _, pattern, *_ in rules.RULES}
WORK_BY_RULE = {r: w for w in CARD["work"] for r in w["rules"]}
PAGE_RE = re.compile(rules._PAGE, re.I)
PRICED_BUCKETS = ("core", "optional")


def settings_for(overrides=None) -> dict:
    s = {"rate": CARD["hourly_rate"], "buffer": CARD["buffer_percent"], "hours_per_day": CARD["hours_per_day"]}
    for key in s:
        value = (overrides or {}).get(key)
        if isinstance(value, (int, float)) and value > 0:
            s[key] = value
    return s


def _work_key(item):
    """Which kind of work does this client line need? Uses the rule that made it, else the same patterns."""
    if item.get("rule") in WORK_BY_RULE:
        return WORK_BY_RULE[item["rule"]]["key"]
    text = f"{item.get('quote', '')}"
    for rule, work in WORK_BY_RULE.items():
        if RULE_RE[rule].search(text):
            return work["key"]
    return None


def _page_count(items):
    names = set()
    for i in items:
        if i.get("rule") == "landing_page" or "landing page" in i.get("quote", "").lower():
            names.add("landing")
        if "pages" in i.get("covers", []) or i.get("rule") in ("pages_list", "page_one"):
            names |= {m.lower() for m in PAGE_RE.findall(i.get("quote", ""))}
            if i.get("kind") == "answer":  # typed answers like "Home, Menu and Contact"
                names |= {p.strip().lower() for p in re.split(r",|\band\b|&", i["quote"]) if 1 < len(p.strip()) < 30}
    return len(names)


def _evidence(item):
    ev = item.get("evidence")
    return {"quote": item["quote"], "message": ev["message"] if ev else None,
            "start": ev["start"] if ev else None, "end": ev["end"] if ev else None, "id": item.get("id")}


def _money(hours, s):
    return round(hours * s["rate"] * (1 + s["buffer"] / 100))


def _line(key, name, hours, tier, weight, evidence, s):
    return {"key": key, "name": name, "tier": tier, "weight": weight, "hours": list(hours),
            "cost": [_money(h, s) for h in hours], "evidence": evidence[:3]}


def work_items(brief, s):
    """(priced lines, unpriced requests, savings from things the client said no to)."""
    kind = brief["project_type"]
    base = CARD["base"][kind]
    lines = {"base": _line("base", base["name"], base["hours"], "base", base["weight"], [], s)}
    unpriced, groups = [], {}
    pool = [i for i in brief["confirmed"] if not i.get("entity")]
    for item in pool:
        key = _work_key(item)
        if key:
            groups.setdefault(("core", key), []).append(item)
        elif item.get("kind") != "answer" and item.get("covers") != ["goal"] and item.get("rule") != "goal":
            if not (set(item.get("covers", [])) & {"goal", "design", "devices", "pages"}) and not item.get("rule"):
                unpriced.append({"text": item["text"], "quote": item["quote"], "reason": "No effort rule for this request yet"})
    for item in brief["assumed"]:
        if item.get("kind") in ("hedged", "deferred") and item.get("evidence"):
            key = _work_key(item)
            if key and ("core", key) not in groups:
                groups.setdefault(("optional", key), []).append(item)
    by_key = {w["key"]: w for w in CARD["work"]}
    goals = [i["evidence"] for i in pool if (i.get("rule") == "goal" or "goal" in i.get("covers", [])) and i.get("evidence")]

    def inside_goal(ev):  # the client said the site is FOR this
        return any(ev and ev["message"] == g["message"] and g["start"] <= ev["start"] and ev["end"] <= g["end"] for g in goals)

    for (tier, key), items in groups.items():
        w = by_key[key]
        line = _line(key, w["name"], w["hours"], tier, w["weight"], [_evidence(i) for i in items], s)
        line["purpose"] = tier == "core" and any(inside_goal(i.get("evidence")) for i in items)
        lines[f"{tier}:{key}"] = line
    pages = _page_count(pool)
    if pages:
        pg = CARD["per_page"]
        hrs = [h * pages for h in pg["hours"]]
        name = "Single landing page" if pages == 1 and any("landing" in i.get("quote", "").lower() for i in pool) else f"{pages} page{'s' if pages > 1 else ''}"
        ev = [_evidence(i) for i in pool if i.get("rule") in ("landing_page", "pages_list", "page_one") or i.get("kind") == "answer" and "pages" in i.get("covers", [])]
        lines["core:pages"] = _line("pages", name, hrs, "core", pg["weight"] * pages, ev, s)
    saved = []
    for item in brief["excluded"]:
        key = _work_key(item)
        priced_now = {l["key"] for l in lines.values()}
        if key and key not in priced_now:  # never list as "saved" something we also priced
            w = by_key[key]
            saved.append({"name": w["name"], "cost": _money(w["hours"][1], s), "quote": item["quote"]})
    return list(lines.values()), unpriced, saved


def _best_subset(items, capacity):
    """Pick the items with the most value that fit the hours. Small exact search (knapsack)."""
    best = {0: (0, 0, ())}  # hours used -> (weight, -hours, keys)
    for it in items:
        h = max(1, math.ceil(it["hours"][1]))
        for used, (w, nh, keys) in list(best.items()):
            total = used + h
            if total <= capacity:
                cand = (w + it["weight"], nh - h, keys + (it["key"],))
                if total not in best or cand[:2] > best[total][:2]:
                    best[total] = cand
    return set(max(best.values(), key=lambda v: (v[0], v[1]))[2])


def _budget(brief, s):
    item = next((i for i in brief["confirmed"] if i.get("entity") == "budget" and i.get("value")), None)
    if not item:
        return {"amount": None, "usable": False, "note": "The client has not given a budget amount yet.", "quote": ""}
    v = item["value"]
    cur = v.get("currency")
    if cur not in (None, CARD["currency"]):
        return {"amount": v["amount"], "currency": cur, "usable": False, "quote": item["quote"],
                "note": f"The budget is in {cur}, but the rate card is in {CARD['currency']}. Set your rate in {cur} to compare."}
    note = "The client did not name a currency, so this assumes " + CARD["currency"] + "." if cur is None else ""
    return {"amount": v["amount"], "currency": CARD["currency"], "usable": True, "quote": item["quote"], "note": note,
            "assumed_currency": cur is None}


def plan(brief, overrides=None) -> dict:
    s = settings_for(overrides)
    lines, unpriced, saved = work_items(brief, s)
    base = next(l for l in lines if l["tier"] == "base")
    core = [l for l in lines if l["tier"] == "core"]
    optional = [l for l in lines if l["tier"] == "optional"]
    budget = _budget(brief, s)
    per_hour = s["rate"] * (1 + s["buffer"] / 100)

    def pack(label, pid, chosen_lines, why):
        sel = [base, *chosen_lines]
        hours = [round(sum(l["hours"][i] for l in sel), 1) for i in range(3)]
        cost = [sum(l["cost"][i] for l in sel) for i in range(3)]
        out = {"id": pid, "label": label, "why": why, "items": [l["key"] for l in sel], "hours": hours, "cost": cost,
               "days": math.ceil(hours[1] / s["hours_per_day"]), "fit": "unknown", "gap": 0}
        if budget["usable"]:
            amount = budget["amount"]
            out["fit"] = "fits" if cost[1] <= amount else "tight" if cost[0] <= amount else "over"
            out["gap"] = max(0, cost[1] - amount)
        return out

    core_hours = sum(l["hours"][1] for l in core)
    forced = [l for l in core if l.get("purpose")]  # what the client said the site is for always stays
    rest = [l for l in core if not l.get("purpose")]
    used = base["hours"][1] + sum(l["hours"][1] for l in forced)
    if budget["usable"]:
        capacity = math.floor(budget["amount"] / per_hour - used)
        why = "The main purpose first, then the most valuable extras that fit the client's budget."
        if capacity < 0:
            why = "Even the main purpose of the site costs more than this budget."
    else:
        capacity = math.floor(core_hours * 0.6 - sum(l["hours"][1] for l in forced))
        why = "The main purpose first, then the most valuable parts, about 60% of the requested scope."
    keep = _best_subset(rest, max(0, capacity))
    essentials = pack("Essentials", "essentials", forced + [l for l in rest if l["key"] in keep], why)
    recommended = pack("Recommended", "recommended", core, "Everything the client asked for.")
    stretch = pack("Stretch", "stretch", core + optional, "Everything, plus the ideas the client was unsure about.")
    packages = [essentials, recommended, stretch]
    if set(essentials["items"]) == set(recommended["items"]):
        packages.remove(essentials)
    if set(stretch["items"]) == set(recommended["items"]):
        packages.remove(stretch)
    return {"currency": CARD["currency"], "rate": s["rate"], "buffer": s["buffer"], "hours_per_day": s["hours_per_day"],
            "disclaimer": CARD["disclaimer"], "formula": f"cost = hours × {s['rate']:g} × (1 + {s['buffer']:g}%)",
            "items": lines, "unpriced": unpriced, "saved": saved, "budget": budget, "packages": packages}


def price_additions(items, overrides=None) -> dict:
    """Price new client requests (a change request) with the same rate card."""
    s = settings_for(overrides)
    priced, unpriced, seen = [], [], set()
    by_key = {w["key"]: w for w in CARD["work"]}
    for item in items:
        key = _work_key(item)
        if key and key not in seen:
            seen.add(key)
            w = by_key[key]
            priced.append(_line(key, w["name"], w["hours"], "change", w["weight"], [_evidence(item)], s))
        elif not key:
            unpriced.append({"text": item["text"], "quote": item["quote"]})
    hours = [round(sum(l["hours"][i] for l in priced), 1) for i in range(3)]
    return {"items": priced, "unpriced": unpriced, "hours": hours, "cost": [sum(l["cost"][i] for l in priced) for i in range(3)],
            "days": math.ceil(hours[1] / s["hours_per_day"]) if priced else 0, "currency": CARD["currency"]}
