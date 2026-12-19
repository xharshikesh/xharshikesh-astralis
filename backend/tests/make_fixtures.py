"""Dumps real API responses so the front-end tests use the true shape.  python -m backend.tests.make_fixtures"""
import json
import os
import tempfile
from pathlib import Path

os.environ["SQLITE_PATH"] = os.path.join(tempfile.mkdtemp(), "fx.db")
os.environ["GEMINI_API_KEY"] = ""

from backend.app import estimate, example, project as P, selftest  # noqa: E402
from backend.app.brief import build_brief  # noqa: E402
from backend.app.models import Extraction  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "frontend" / "src" / "__fixtures__"


def dump(name, data):
    (OUT / f"{name}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    p = P.create("website", [example.MESSAGE], example.EXTRACTION, True, timing={"ai_source": "live", "ai_ms": 2412, "first_paint_ms": 61})
    P.open_project(P.token_for(p, "client"))
    dump("edit", P.view(p, "edit"))
    dump("client", P.view(p, "client"))
    dump("view", P.view(p, "view"))
    P.set_estimate(p, published=True)
    dump("edit_published", P.view(p, "edit"))
    dump("client_published", P.view(p, "client"))
    P.choose_package(p, "recommended")
    P.save_answers(p, {"payments": "UPI only"}, "client")
    P.save_decisions(p, {a["id"]: "approved" for a in p["versions"][-1]["brief"]["assumed"]}, {}, "client")
    rec = P.sign(p, "Meera Shah")
    dump("edit_signed", P.view(p, "edit"))
    P.add_reply(p, "I also want a blog. Budget is now 30000 rupees.",
                Extraction.model_validate({"requirements": [{"text": "A blog", "quote": "I also want a blog", "covers": ["features"]}]}), True)
    dump("edit_changed", P.view(p, "edit"))
    dump("client_changed", P.view(p, "client"))
    dump("verify", P.verify(rec["fingerprint"]))
    dump("proofpack", P.proof_pack(p))
    brief = build_brief(None, [example.MESSAGE], "website")
    dump("preview", {"brief": brief, "estimate": estimate.plan(brief), "ms": 1})
    dump("selftest", selftest.run())
    dump("proof", selftest.check_claim(["We don't need online payments."], "wants payments", "online payments", "include"))
    print("fixtures written to", OUT)


if __name__ == "__main__":
    main()
