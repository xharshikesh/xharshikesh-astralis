"""A project = one client conversation, its versions, and who may do what.

Three secret links ("capability links") per project:
    edit    the developer: everything
    client  the client: read, answer questions, approve assumptions, sign
    view    anyone with the link: read only
The server checks the link on every request. Hiding a button is not security.
"""
import copy
import hmac
import secrets
import time
from datetime import datetime, timezone

from . import agent, estimate, seal, store, trace
from .brief import ENGINE_VERSION, build_brief, load_checklist
from .diff import change_message, diff, scope_changes
from .models import Extraction

MAX_VERSIONS = 40
MAX_THREAD_CHARS = 12000


class ProjectError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _event(project, kind, by, detail=""):
    project["events"].append({"at": now(), "type": kind, "by": by, "detail": detail})
    project["events"] = project["events"][-200:]


def _rebuild(project, version):
    started = time.perf_counter()
    extraction = Extraction.model_validate(version["extraction"]) if version["extraction"] else None
    version["brief"] = build_brief(
        extraction, version["messages"], project["project_type"], version["answers"], version["decisions"],
        version["ai_used"], version["ai_note"], version.get("mode"),
    )
    version["brief"]["sources"] = version["sources"]
    version.setdefault("timing", {})["build_ms"] = round((time.perf_counter() - started) * 1000)


def _version(project, n, messages, sources, extraction, ai_used, ai_note, mode, answers, decisions, timing=None,
             est=None, published=False, refining=False):
    sources = (list(sources or []) + ["typed"] * len(messages))[: len(messages)]
    version = {"n": n, "at": now(), "messages": messages, "sources": sources,
               "extraction": extraction.model_dump() if extraction else None,
               "ai_used": ai_used, "ai_note": ai_note, "mode": mode, "answers": answers, "decisions": decisions,
               "timing": dict(timing or {}), "est": dict(est or {}), "published": published, "package_choice": None,
               "refining": refining, "sealed": None, "brief": None}
    _rebuild(project, version)
    return version


def create(project_type, messages, extraction, ai_used, ai_note="", mode=None, sources=None, timing=None, refining=False):
    project = {"id": secrets.token_urlsafe(6), "project_type": project_type, "created_at": now(),
               "keys": {role: secrets.token_urlsafe(12) for role in ("edit", "client", "view")},
               "versions": [], "signoffs": [], "events": [], "trace": []}
    version = _version(project, 1, messages, sources, extraction, ai_used, ai_note, mode, {}, {}, timing, refining=refining)
    project["versions"].append(version)
    agent.record_pipeline(project, version, "read")
    _event(project, "created", "developer", "Brief created from the client's message")
    store.put(project)
    return project


def upgrade(project_id, extraction, ai_used, ai_note, mode, timing=None):
    """The instant rule-engine brief gets the AI's reading when it arrives. Only ever touches version 1."""
    project = store.get(project_id)
    if not project:
        return None
    version = project["versions"][-1]
    if len(project["versions"]) != 1 or version["sealed"]:
        return project
    version.update(extraction=extraction.model_dump() if extraction else None, ai_used=ai_used, ai_note=ai_note,
                   mode=mode, refining=False)
    version["timing"].update(timing or {})
    _rebuild(project, version)
    agent.record_pipeline(project, version, "ai_refine")
    store.put(project)
    return project


# ---- who is asking ------------------------------------------------------------------
def token_for(project, role):
    return f"{project['id']}.{project['keys'][role]}"


def open_project(token: str):
    """Return (project, role) or raise a 404. Same message for every failure, so nothing leaks."""
    pid, _, secret = (token or "").partition(".")
    project = store.get(pid) if pid and secret else None
    if project:
        for role, key in project["keys"].items():
            if hmac.compare_digest(secret, key):
                return project, role
    raise ProjectError("This link is not valid. Ask for a new one.", 404)


def need(role, *allowed):
    if role not in allowed:
        raise ProjectError("This link cannot do that.", 403)


# ---- changing a project -----------------------------------------------------------------
def working(project):
    """The version being edited. If the current one is already signed, start a new one first."""
    cur = project["versions"][-1]
    if cur["sealed"]:
        if len(project["versions"]) >= MAX_VERSIONS:
            raise ProjectError("This project has too many versions. Please start a new brief.")
        cur = copy.deepcopy(cur)
        cur.update(n=cur["n"] + 1, at=now(), sealed=None)
        project["versions"].append(cur)
        _event(project, "new_version", "system", f"Started version {cur['n']} because version {cur['n'] - 1} was signed")
    return cur


def add_reply(project, message, extraction, ai_used, ai_note="", mode=None, source="typed", timing=None):
    cur = project["versions"][-1]
    messages = [*cur["messages"], message]
    if sum(len(m) for m in messages) > MAX_THREAD_CHARS:
        raise ProjectError("This conversation is too long. Please start a new brief.")
    if len(project["versions"]) >= MAX_VERSIONS:
        raise ProjectError("This project has too many versions. Please start a new brief.")
    version = _version(project, cur["n"] + 1, messages, [*cur["sources"], source], extraction, ai_used, ai_note, mode,
                       copy.deepcopy(cur["answers"]), copy.deepcopy(cur["decisions"]), timing,
                       copy.deepcopy(cur.get("est")), cur.get("published", False))
    project["versions"].append(version)
    _event(project, "reply", "developer", f"Client reply added (version {version['n']})")
    agent.record_pipeline(project, version, "read")
    store.put(project)
    return version


def save_answers(project, answers, by):
    valid = {c["id"] for c in load_checklist(project["project_type"])}
    cur = working(project)
    saved = 0
    for cid, text in answers.items():
        if cid in valid and text.strip():
            cur["answers"][cid] = {"text": text.strip()[:500], "by": by, "at": now()}
            saved += 1
    if not saved:
        raise ProjectError("Type at least one answer first.")
    _rebuild(project, cur)
    _event(project, "answers", by, f"{saved} answer(s) saved")
    trace.append(project, "answers_saved", {"count": saved, "ids": sorted(answers)[:12]}, by=by, version=cur["n"])
    agent.record_pipeline(project, cur, "update")
    store.put(project)


def save_decisions(project, decisions, comments, by):
    cur = working(project)
    known = {a["id"] for a in cur["brief"]["assumed"]}
    for aid, state in decisions.items():
        if aid not in known:
            continue
        if state == "undecided":
            cur["decisions"].pop(aid, None)
        else:
            cur["decisions"][aid] = {"state": state, "by": by, "at": now(), "comment": comments.get(aid, "")}
    _rebuild(project, cur)
    _event(project, "assumptions", by, "Assumption decisions saved")
    trace.append(project, "assumptions_decided", {s: sum(1 for v in decisions.values() if v == s) for s in ("approved", "rejected", "undecided")},
                 by=by, version=cur["n"])
    store.put(project)


def set_estimate(project, rate=None, buffer=None, hours_per_day=None, published=None):
    cur = working(project)
    changed = {}
    for key, value in (("rate", rate), ("buffer", buffer), ("hours_per_day", hours_per_day)):
        if value is not None and cur["est"].get(key) != value:
            cur["est"][key], changed[key] = value, value
    if published is not None and bool(published) != bool(cur.get("published")):
        cur["published"], changed["published"] = bool(published), bool(published)
    if not changed:
        return
    if cur.get("package_choice") and ({"rate", "buffer", "hours_per_day"} & set(changed) or changed.get("published") is False):
        cur["package_choice"] = None  # the price changed under the client, so their choice no longer stands
    trace.append(project, "estimate_settings", changed, by="developer", version=cur["n"])
    _event(project, "estimate", "developer", "Packages published to the client" if changed.get("published") else "Estimate settings changed")
    store.put(project)


def choose_package(project, package_id):
    cur = project["versions"][-1]
    if cur["sealed"]:
        raise ProjectError("This version is already signed.", 409)
    if not cur.get("published"):
        raise ProjectError("The packages have not been shared with you yet.", 409)
    plan = estimate.plan(cur["brief"], cur.get("est"))
    pkg = next((p for p in plan["packages"] if p["id"] == package_id), None)
    if not pkg:
        raise ProjectError("That package is not available.")
    by_key = {line["key"]: line for line in plan["items"]}
    cur["package_choice"] = {"id": pkg["id"], "label": pkg["label"], "items": [by_key[k]["name"] for k in pkg["items"]],
                             "cost": pkg["cost"], "days": pkg["days"], "currency": plan["currency"], "at": now()}
    trace.append(project, "package_chosen", {"package": pkg["id"], "likely": pkg["cost"][1]}, by="client", version=cur["n"])
    _event(project, "package", "client", f"The client chose the {pkg['label']} package")
    store.put(project)


def sign(project, name):
    cur = project["versions"][-1]
    brief = cur["brief"]
    if cur["sealed"]:
        raise ProjectError("This version is already signed.", 409)
    if not brief["confirmed"]:
        raise ProjectError("There is nothing confirmed to sign yet.", 409)
    if any(a.get("decision") and a["decision"]["state"] == "rejected" for a in brief["assumed"]):
        raise ProjectError("You marked an assumption as wrong. Ask the developer to update the brief first.", 409)
    if cur.get("published") and not cur.get("package_choice"):
        raise ProjectError("Please choose a package first.", 409)
    chain = project.get("trace", [])
    head, length = (chain[-1]["hash"] if chain else ""), len(chain)  # the recorder as it stood at signing
    canon = seal.canonical(brief, project["id"], cur.get("package_choice"), head)
    previous = project["signoffs"][-1]["fingerprint"] if project["signoffs"] else ""
    fingerprint = seal.fingerprint(canon, previous)
    record = {"name": name, "at": now(), "version": cur["n"], "fingerprint": fingerprint, "previous": previous,
              "in_scope": len(canon["in_scope"]), "trace_head": head, "trace_len": length,
              "package": cur["package_choice"]["label"] if cur.get("package_choice") else "",
              "not_agreed": len(canon["not_agreed"]["open_questions"]) + len(canon["not_agreed"]["unapproved_assumptions"])}
    cur["sealed"] = record
    project["signoffs"].append(record)
    trace.append(project, "signed", {"fingerprint": fingerprint[:16], "version": cur["n"]}, by="client", version=cur["n"])
    _event(project, "signed", "client", f"{name} approved version {cur['n']}")
    store.put(project)
    store.index_seal(fingerprint, project["id"])
    return record


def verify(fingerprint):
    pid = store.project_for_seal(fingerprint)
    project = store.get(pid) if pid else None
    if not project:
        return {"found": False}
    record = next((r for r in project["signoffs"] if r["fingerprint"] == fingerprint), None)
    version = next((v for v in project["versions"] if v["n"] == record["version"]), None) if record else None
    if not version:
        return {"found": False}
    canon = seal.canonical(version["brief"], project["id"], version.get("package_choice"), record.get("trace_head", ""))
    intact = seal.fingerprint(canon, record["previous"]) == fingerprint
    log = trace.verify(project.get("trace", []), record.get("trace_len"))
    return {"found": True, "intact": intact, "signed_by": record["name"], "signed_at": record["at"],
            "version": record["version"], "previous": record["previous"], "in_scope": record["in_scope"],
            "not_agreed": record["not_agreed"], "package": record.get("package", ""),
            "changed_since": project["versions"][-1]["n"] > record["version"],
            "agent_log_intact": log["ok"] and log["head"] == record.get("trace_head", ""), "agent_log_events": log["events"],
            "canonical_text": seal.canonical_text(canon), "project_type": project["project_type"]}


def proof_pack(project):
    """Everything needed to re-run the project offline: python -m backend.tools.replay pack.json"""
    return {"engine": ENGINE_VERSION, "project_id": project["id"], "project_type": project["project_type"],
            "created_at": project["created_at"],
            "versions": [{k: v[k] for k in ("n", "at", "messages", "sources", "extraction", "ai_used", "ai_note", "mode",
                                            "answers", "decisions", "est", "published", "package_choice", "sealed")}
                         for v in project["versions"]],
            "signoffs": project["signoffs"], "trace": project.get("trace", []),
            "note": "The AI's raw answer is frozen inside each version, so the brief can be rebuilt exactly."}


def _client_plan(plan):
    """What the client may see: prices and what is inside, never your hours, rate or formula."""
    by_key = {line["key"]: line for line in plan["items"]}
    return {"currency": plan["currency"], "disclaimer": "Indicative prices. The final price is what you both agree.",
            "budget": {k: plan["budget"].get(k) for k in ("amount", "usable", "currency")},
            "packages": [{"id": p["id"], "label": p["label"], "why": p["why"], "cost": p["cost"], "days": p["days"],
                          "fit": p["fit"], "gap": p["gap"],
                          "items": [{"name": by_key[k]["name"], "quote": (by_key[k]["evidence"][0]["quote"] if by_key[k]["evidence"] else "")}
                                    for k in p["items"]]} for p in plan["packages"]]}


def view(project, role):
    versions = project["versions"]
    cur = versions[-1]
    last_sign = project["signoffs"][-1] if project["signoffs"] else None
    brief = copy.deepcopy(cur["brief"])
    out = {"id": project["id"], "role": role, "project_type": project["project_type"], "version": cur["n"],
           "signed_current": bool(cur["sealed"]), "signoff": last_sign, "signoffs": project["signoffs"],
           "answers": cur["answers"], "timing": cur.get("timing", {}), "refining": bool(cur.get("refining")),
           "published": bool(cur.get("published")), "package_choice": cur.get("package_choice"), "engine": ENGINE_VERSION}
    changes = None
    if last_sign and last_sign["version"] < cur["n"]:
        sealed = versions[last_sign["version"] - 1]["brief"]
        changes = scope_changes(sealed, cur["brief"])
        if role == "edit":
            signed_on = last_sign["at"][:10]
            changes["pricing"] = estimate.price_additions(changes["additions"], cur.get("est"))
            changes["message_en"] = change_message(changes, signed_on, "en", changes["pricing"])
            changes["message_hi"] = change_message(changes, signed_on, "hi", changes["pricing"])
        out["scope_changes"] = changes
    if role == "client":
        for hidden in ("audit", "readiness", "coverage"):
            brief.pop(hidden, None)
        if cur.get("published"):
            out["estimate"] = _client_plan(estimate.plan(cur["brief"], cur.get("est")))
    out["brief"] = brief
    if role == "edit":
        out["estimate"] = estimate.plan(cur["brief"], cur.get("est"))
        out["agent"] = agent.mission(project, changes)
        out["diff"] = diff(versions[-2]["brief"], cur["brief"]) if len(versions) > 1 else None
        out["tokens"] = {r: token_for(project, r) for r in ("edit", "client", "view")}
        out["events"] = project["events"][-60:]
        out["versions"] = [{"n": v["n"], "at": v["at"], "messages": len(v["messages"]),
                            "score": v["brief"]["readiness"]["score"], "label": v["brief"]["readiness"]["label"],
                            "sealed": v["sealed"]["fingerprint"] if v["sealed"] else None} for v in versions]
    if role == "view":
        out["diff"] = None
    return out
