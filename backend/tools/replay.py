"""Rebuild a project from its proof pack, offline, and check everything still adds up.

    python -m backend.tools.replay scopeline-proof-pack.json

It needs no server and no AI: the AI's raw answer is frozen inside the pack, and the brief builder is
plain deterministic code. It checks (1) the agent's flight recorder chain, (2) that each signed brief
rebuilds to exactly the same fingerprint, and (3) that the log at signing time matches what was sealed.
"""
import json
import sys

from backend.app import seal, trace
from backend.app.brief import ENGINE_VERSION, build_brief
from backend.app.models import Extraction


def check(pack: dict) -> list[tuple[bool, str]]:
    results = []
    if pack.get("engine") != ENGINE_VERSION:
        results.append((False, f"Pack was made by {pack.get('engine')}, this is {ENGINE_VERSION}. Results may differ."))
    chain = trace.verify(pack["trace"])
    results.append((chain["ok"], f"Agent flight recorder: {chain['events']} events chained" +
                    ("" if chain["ok"] else f", BROKEN at event {chain['broken_at']}")))
    for v in pack["versions"]:
        extraction = Extraction.model_validate(v["extraction"]) if v["extraction"] else None
        brief = build_brief(extraction, v["messages"], pack["project_type"], v["answers"], v["decisions"],
                            v["ai_used"], v["ai_note"], v.get("mode"))
        brief["sources"] = v["sources"]
        if not v["sealed"]:
            results.append((True, f"Version {v['n']}: rebuilt ({len(brief['confirmed'])} confirmed, {len(brief['missing'])} open), not signed"))
            continue
        rec = v["sealed"]
        canon = seal.canonical(brief, pack["project_id"], v["package_choice"], rec["trace_head"])
        same = seal.fingerprint(canon, rec["previous"]) == rec["fingerprint"]
        log = trace.verify(pack["trace"], rec["trace_len"])
        results.append((same, f"Version {v['n']}: signed by {rec['name']}. Rebuilt brief "
                        + ("matches the sealed fingerprint" if same else "does NOT match the sealed fingerprint")))
        results.append((log["ok"] and log["head"] == rec["trace_head"], f"Version {v['n']}: agent log at signing matches the seal"))
    return results


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    results = check(json.load(open(sys.argv[1], encoding="utf-8")))
    for ok, line in results:
        print(("PASS  " if ok else "FAIL  ") + line)
    print("\nALL CHECKS PASSED" if all(ok for ok, _ in results) else "\nSOMETHING DOES NOT ADD UP")
    raise SystemExit(0 if all(ok for ok, _ in results) else 1)


if __name__ == "__main__":
    main()
