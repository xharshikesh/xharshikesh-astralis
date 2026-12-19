"""Fast tests. Run:  python -m pytest backend/tests"""
import os
import tempfile

import pytest

os.environ["SQLITE_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["GEMINI_API_KEY"] = ""

from backend.app import example, project as P, rules, seal, selftest  # noqa: E402
from backend.app.brief import build_brief  # noqa: E402
from backend.app.diff import scope_changes  # noqa: E402
from backend.app.models import Extraction  # noqa: E402
from backend.app.verify import find_quote, judge  # noqa: E402

MSG = ["I need a website for my bakery. Maybe online payments later. We are happy to wait."]


def ext(*reqs, guesses=()):
    return Extraction.model_validate({"requirements": list(reqs), "assumptions": [{"text": g} for g in guesses]})


# ---------- verifier ----------
def test_real_quote_is_found_with_offsets():
    ev = find_quote("Website for my  bakery", MSG)
    assert MSG[0][ev["start"]:ev["end"]] == "website for my bakery"


def test_invented_quote_is_rejected():
    assert find_quote("free delivery", MSG) is None


def test_part_of_a_word_is_rejected():
    assert find_quote("app", MSG) is None


def test_curly_quotes_and_case_are_ignored():
    assert find_quote("shop's", ["My SHOP’S sale"])


@pytest.mark.parametrize("text,quote,polarity,bucket", [
    ("We don't need online payments.", "online payments", "include", "assumed"),   # flipped meaning blocked
    ("We don't need online payments.", "online payments", "exclude", "excluded"),  # real no recorded
    ("We need online payments.", "online payments", "exclude", "assumed"),         # AI invents a no
    ("Maybe a blog.", "a blog", "include", "assumed"),
    ("A blog later.", "A blog", "include", "assumed"),
    ("payment nahi chahiye", "payment", "exclude", "excluded"),
    ("Launch no later than 15 January", "15 January", "include", "confirmed"),     # not a negation
    ("shayad blog chahiye", "blog", "include", "assumed"),
])
def test_two_key_confirmation(text, quote, polarity, bucket):
    assert judge(quote, polarity, [text])["bucket"] == bucket


# ---------- rule engine ----------
def status(*messages):
    return rules.resolve(list(messages))[0]


def test_budget_without_currency_is_partial():
    assert status("Budget is around 20k.")["budget"]["state"] == "partial"


def test_budget_with_currency_is_answered():
    assert status("Budget 25,000 rupees")["budget"]["state"] == "answered"


def test_students_are_not_money():
    assert "budget" not in status("I have 40 students")


def test_vague_deadline_is_partial_and_real_date_is_answered():
    assert status("live before my shop's anniversary sale")["deadline"]["state"] == "partial"
    assert status("Launch by 15 January")["deadline"]["state"] == "answered"


def test_event_date_is_not_the_launch_date():
    assert status("a landing page for our college fest on 12 February")["deadline"]["note"] == "event_date"


def test_event_then_event_date_resolves_the_deadline():
    st = status("live before my shop's anniversary sale", "Sale is on 15 February")
    assert st["deadline"]["state"] == "answered"


def test_later_budget_wins_and_conflict_is_flagged():
    _, conflicts, _ = rules.resolve(["Budget is 20000 rupees.", "Actually budget is 30000 rupees."])
    assert len(conflicts) == 1


# ---------- brief ----------
def test_only_proved_items_are_confirmed():
    e = ext({"text": "Bakery site", "quote": "website for my bakery", "covers": ["goal"]},
            {"text": "Delivery", "quote": "free delivery", "covers": ["fulfilment"]},
            {"text": "Payments", "quote": "online payments", "covers": ["payments"]})
    b = build_brief(e, MSG, "website", ai_used=True)
    assert "Delivery" not in [i["text"] for i in b["confirmed"]]
    assert "Payments" not in [i["text"] for i in b["confirmed"]]
    assert {"payments", "fulfilment"} <= {m["id"] for m in b["missing"]}


def test_ai_cannot_claim_budget_or_date():
    e = ext({"text": "Budget", "quote": "Budget is 20k", "covers": ["budget"]})
    assert build_brief(e, ["Budget is 20k."], "website", ai_used=True)["coverage"]["budget"] == "partial"


def test_example_matches_the_round1_plan():
    b = build_brief(example.EXTRACTION, [example.MESSAGE], "website", ai_used=True)
    assert len(b["confirmed"]) == 5 and not b["excluded"]
    assert b["missing"][0]["id"] == "payments" and b["readiness"]["band"] == "not_ready"
    assert "20k" in next(i for i in b["confirmed"] if i.get("entity") == "budget")["quote"]


def test_rules_only_mode_works_without_ai():
    b = build_brief(None, [example.MESSAGE], "website", ai_used=False)
    assert len(b["confirmed"]) >= 4 and b["audit"]["mode"] == "rules"


def test_every_shown_quote_is_a_slice_of_the_client_message():
    for example_ in example.EXAMPLES:
        b = build_brief(None, example_["messages"], example_["type"])
        for item in b["confirmed"] + b["excluded"]:
            if item["evidence"]:
                ev = item["evidence"]
                assert example_["messages"][ev["message"]][ev["start"]:ev["end"]] == item["quote"]


def test_typed_answers_close_questions():
    b = build_brief(None, [example.MESSAGE], "website", answers={
        m["id"]: {"text": "ok", "by": "client", "at": "x"} for m in build_brief(None, [example.MESSAGE], "website")["missing"]})
    assert b["missing"] == []


def test_hinglish_removes_english_assumption():
    b = build_brief(None, ["website chahiye for my shop, mere paas logo hai"], "website")
    assert not any("English" in a["text"] for a in b["assumed"])
    assert any(m["id"] == "language" for m in b["missing"])


def test_selftest_all_attacks_blocked():
    result = selftest.run()
    assert result["passed"] == result["total"], [c["name"] for c in result["cases"] if not c["passed"]]


# ---------- projects, roles, sealing ----------
def make():
    return P.create("website", [example.MESSAGE], example.EXTRACTION, True)


def test_roles_are_enforced():
    p = make()
    assert P.open_project(P.token_for(p, "view"))[1] == "view"
    with pytest.raises(P.ProjectError):
        P.open_project(p["id"] + ".wrong")
    with pytest.raises(P.ProjectError):
        P.need("view", "edit", "client")


def test_sign_and_verify_and_tamper_detection():
    p = make()
    rec = P.sign(p, "Meera Shah")
    assert P.verify(rec["fingerprint"])["intact"]
    p["versions"][0]["brief"]["confirmed"][0]["text"] = "Something else"
    from backend.app import store
    store.put(p)
    assert not P.verify(rec["fingerprint"])["intact"]


def test_cannot_sign_with_rejected_assumption():
    p = make()
    a = p["versions"][-1]["brief"]["assumed"][0]
    P.save_decisions(p, {a["id"]: "rejected"}, {}, "client")
    with pytest.raises(P.ProjectError):
        P.sign(p, "Meera Shah")


def test_editing_after_signoff_starts_a_new_version_and_keeps_the_seal():
    p = make()
    rec = P.sign(p, "Meera Shah")
    P.save_answers(p, {"payments": "UPI"}, "developer")
    assert p["versions"][-1]["n"] == 2 and p["versions"][0]["sealed"]["fingerprint"] == rec["fingerprint"]
    assert P.verify(rec["fingerprint"])["intact"]


def test_scope_creep_only_counts_new_messages():
    p = make()
    P.sign(p, "Meera Shah")
    P.add_reply(p, "I also want a blog. Budget is now 30000 rupees.",
                ext({"text": "A blog", "quote": "I also want a blog", "covers": ["features"]}), True)
    sc = P.view(p, "edit")["scope_changes"]
    assert [a["text"] for a in sc["additions"]] == ["A blog"] and sc["changes"] and sc["is_change_request"]


def test_answering_an_open_question_is_not_scope_creep():
    p = make()
    P.sign(p, "Meera Shah")
    P.save_answers(p, {"payments": "UPI"}, "client")
    sc = P.view(p, "edit")["scope_changes"]
    assert not sc["additions"] and sc["clarifications"]


def test_client_view_hides_developer_only_data():
    p = make()
    brief = P.view(p, "client")["brief"]
    assert "readiness" not in brief and "audit" not in brief and "tokens" not in P.view(p, "client")


def test_identical_projects_get_different_fingerprints():
    a, b = make(), make()
    assert P.sign(a, "Meera Shah")["fingerprint"] != P.sign(b, "Meera Shah")["fingerprint"]


def test_seal_is_deterministic():
    p = make()
    canon = seal.canonical(p["versions"][0]["brief"], p["id"])
    assert seal.fingerprint(canon) == seal.fingerprint(canon) and seal.fingerprint(canon, "x") != seal.fingerprint(canon)


# ---------- API ----------
def test_api_flow():
    from fastapi.testclient import TestClient
    from backend.app.main import app
    c = TestClient(app)
    r = c.post("/api/analyze", json={"project_type": "website", "messages": [example.MESSAGE]})
    assert r.status_code == 200
    tok = r.json()["tokens"]
    assert c.post(f"/api/p/{tok['view']}/answers", json={"answers": {"payments": "UPI"}}).status_code == 403
    assert c.post(f"/api/p/{tok['client']}/answers", json={"answers": {"payments": "UPI"}}).status_code == 200
    assert c.get("/api/p/nope.nope").status_code == 404
    assert c.post("/api/analyze", json={"project_type": "website", "messages": ["hi"]}).status_code == 422
    pdf = c.get(f"/api/p/{tok['view']}/pdf")
    assert pdf.content[:4] == b"%PDF"


# ---------- regressions found by the harnesses ----------
def test_contraction_fragment_is_not_a_whole_word():
    assert find_quote("don'", ["We don't need payments."]) is None
    assert find_quote("shop's", ["my shop's sale"])


def test_repeated_words_take_the_cautious_reading():
    text = ["I enquire about packages. Not sure about online booking."]
    assert judge("about", "include", text)["bucket"] == "assumed"


def test_adversarial_harness_lets_nothing_through():
    from backend.tests import adversarial
    total, failures = adversarial.main(verbose=False)
    assert total > 300 and failures == []


def test_rule_engine_never_closes_a_question_wrongly():
    from backend.tests import evaluate
    false_closed, hit, answered = evaluate.main(verbose=False)
    assert false_closed == [] and hit / answered >= 0.9
