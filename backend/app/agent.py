"""The Scope Agent: a policy-driven planner with human checkpoints.

It does NOT improvise. The AI is used for one thing (reading messy language). Every decision after
that is a plain, testable tool: verify, resolve, score, estimate, draft. Each time something happens
(a message, an answer, an approval) the agent re-plans: it runs the safe steps itself and queues the
steps that need a human, saying who owns each one. Everything it does is written to the flight recorder.
"""
from . import estimate, trace
from .brief import ENGINE_VERSION


def record_pipeline(project, version, stage="read"):
    """Log what the pipeline actually produced for this version (counts and results, not guesses)."""
    brief, n = version["brief"], version["n"]
    audit, timing = brief["audit"], version.get("timing") or {}
    add = lambda tool, summary, ms=0, ok=True: trace.append(project, tool, summary, ms=ms, ok=ok, version=n)  # noqa: E731
    if stage == "read":
        counts = {}
        for s in version.get("sources") or []:
            counts[s] = counts.get(s, 0) + 1
        add("ingest", {"messages": len(brief["messages"]), "chars": sum(len(m) for m in brief["messages"]), "sources": counts})
    add("ai_extract", {"mode": audit["mode"], "source": timing.get("ai_source", "none"), "proposed": audit["proposed"],
                       "note": audit["ai_note"][:120]}, ms=timing.get("ai_ms", 0), ok=audit["mode"] != "rules" or not audit["ai_note"])
    kinds = {}
    for b in audit["blocked"]:
        kinds[b["kind"]] = kinds.get(b["kind"], 0) + 1
    add("verify_claims", {"proposed": audit["proposed"], "verified": audit["verified"], "blocked": kinds})
    add("rule_engine", {"found": audit["rule_found"], "agreed_with_ai": audit["agreed"]}, ms=timing.get("build_ms", 0))
    cov = brief["coverage"]
    add("resolve_entities", {"budget": cov.get("budget"), "deadline": cov.get("deadline"), "conflicts": len(brief["conflicts"])})
    add("coverage", {s: sum(1 for v in cov.values() if v == s) for s in ("answered", "assumed", "partial", "missing")})
    add("readiness", {"score": brief["readiness"]["score"], "band": brief["readiness"]["band"]})
    if stage == "read":
        add("draft_questions", {"count": len(brief["missing"]), "languages": "en,hi"})
    plan = estimate.plan(brief, version.get("est"))
    best = next((p for p in plan["packages"] if p["id"] == "essentials"), plan["packages"][0])
    add("estimate", {"lines": len(plan["items"]), "packages": len(plan["packages"]), "essentials_fit": best["fit"],
                     "unpriced": len(plan["unpriced"])})


def agenda(project, scope_changes=None):
    """What is done, what the agent is waiting on, and who owns the next step."""
    cur = project["versions"][-1]
    brief, events = cur["brief"], project["events"]
    plan = estimate.plan(brief, cur.get("est"))
    audit = brief["audit"]
    steps = []

    def step(sid, title, status, detail="", tab=None):
        steps.append({"id": sid, "title": title, "status": status, "detail": detail, "tab": tab})

    live = "AI plus rule engine" if audit["mode"] == "ai+rules" else "rule engine only" if audit["mode"] == "rules" else "a recorded AI run"
    step("read", f"Read {len(brief['messages'])} message(s)", "done", f"Reader: {live}.")
    step("prove", "Proved every claim against the client's words", "done",
         f"{audit['verified']} of {audit['proposed']} AI claims proved, {len(audit['blocked'])} blocked." if audit["proposed"] else "The rule engine's findings carry exact quotes.", "proof")
    if brief["conflicts"]:
        step("conflicts", "Settle the client's change of mind", "you", brief["conflicts"][0]["summary"], "brief")
    rejected = [a for a in brief["assumed"] if a.get("decision") and a["decision"]["state"] == "rejected"]
    if rejected:
        step("rejected", "Talk to the client about the guess they rejected", "you", rejected[0]["text"], "brief")
    if brief["missing"]:
        step("ask", f"Send the client {len(brief['missing'])} question(s)", "you", "A message is drafted in English and Hinglish.", "ask")
    else:
        step("ask", "Every checklist question is answered", "done")
    best = next((p for p in plan["packages"] if p["id"] == "essentials"), plan["packages"][0])
    fit = {"fits": "fits the budget", "tight": "is tight against the budget", "over": "is over the budget", "unknown": "has no budget to compare"}[best["fit"]]
    step("estimate", f"Priced {len(plan['items'])} lines into {len(plan['packages'])} package(s)", "done",
         f"{best['label']} ₹{best['cost'][1]:,} {fit}." + (f" {len(plan['unpriced'])} request(s) have no effort rule." if plan["unpriced"] else ""), "estimate")
    signed = bool(cur["sealed"])
    if signed:
        step("package", "Package agreed" if cur.get("package_choice") else "No package was needed", "done",
             cur["package_choice"]["label"] if cur.get("package_choice") else "", "estimate")
    elif not cur.get("published"):
        step("publish", "Review the packages and publish them to the client", "you", "The client cannot see prices until you publish.", "estimate")
    elif not cur.get("package_choice"):
        step("package", "Waiting for the client to choose a package", "client", "", "estimate")
    else:
        step("package", f"Client chose {cur['package_choice']['label']}", "done", "", "estimate")
    change = bool(scope_changes and scope_changes.get("is_change_request"))
    if change:
        step("change", "Send the priced change order", "you", "The client asked for something that was not in the signed brief.", "history")
    if signed:
        step("sign", "Client approved and the brief is sealed", "done", project["signoffs"][-1]["fingerprint"][:16] + "…", "history")
        if not change:
            step("watch", "Watching for change requests", "watching", "Paste any new client message and the agent re-plans.", "ask")
    else:
        opened = any(e["type"] == "client_opened" for e in events)
        step("sign", "Waiting for the client to approve", "client", "They have opened the link." if opened else "They have not opened their link yet.", "ask")
    return steps


def mission(project, scope_changes=None) -> dict:
    chain = project.get("trace", [])
    return {"agenda": agenda(project, scope_changes), "trace": chain[-60:], "trace_total": len(chain),
            "trace_ok": trace.verify(chain)["ok"], "engine": ENGINE_VERSION}
