"""Tests for the final-round features. Run:  python -m pytest backend/tests"""
import json
import os
import random
import tempfile
import time

import httpx
import pytest

os.environ["SQLITE_PATH"] = os.path.join(tempfile.mkdtemp(), "final.db")
os.environ["GEMINI_API_KEY"] = ""

from backend.app import agent, ai, estimate, example, main, project as P, trace  # noqa: E402
from backend.app.brief import build_brief  # noqa: E402
from backend.app.models import Extraction  # noqa: E402
from backend.tools import replay  # noqa: E402

DENTAL = ("Hi, I need a website for my dental clinic so patients can book appointments online. "
          "Maybe a blog later. Pages: Home, About, Contact. Pay by UPI. Budget is 20000 rupees.")


@pytest.fixture(autouse=True)
def calm_ai():
    ai.BREAKER.fails, ai.BREAKER.open_until = 0, 0.0
    yield
    ai.BREAKER.fails, ai.BREAKER.open_until = 0, 0.0


def ext(*reqs):
    return Extraction.model_validate({"requirements": list(reqs), "assumptions": []})


def make(message=DENTAL):
    return P.create("website", [message], None, False)


# ---------- demo-proof layer ----------
def fake_ok(monkeypatch, counter):
    def post(url, **kw):
        counter["n"] += 1

        class R:
            status_code = 200

            def json(self):
                return {"candidates": [{"content": {"parts": [{"text": '{"requirements":[{"text":"x","quote":"website"}]}'}]}}]}
        return R()
    monkeypatch.setattr(ai.httpx, "post", post)


def test_same_message_twice_costs_one_network_call(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    counter = {"n": 0}
    fake_ok(monkeypatch, counter)
    msg = [f"I need a website number {random.random()}"]
    assert ai.extract_with_info(msg, "website", [])[1]["source"] == "live"
    assert ai.extract_with_info(msg, "website", [])[1]["source"] == "cache"
    assert counter["n"] == 1


def test_breaker_opens_then_fails_fast(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(ai.httpx, "post", lambda *a, **k: (_ for _ in ()).throw(httpx.ConnectError("down")))
    for n in range(3):
        with pytest.raises(ai.AIError):
            ai.extract_with_info([f"unique failing message {n} {random.random()}"], "website", [])
    assert ai.BREAKER.state() == "open"
    started = time.perf_counter()
    with pytest.raises(ai.AIError):
        ai.extract_with_info([f"another {random.random()} message here"], "website", [])
    assert time.perf_counter() - started < 0.2


def test_time_budget_stops_a_slow_ai(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(ai, "BUDGET", 2.0)

    def slow(*a, **k):
        time.sleep(0.7)
        raise httpx.ReadTimeout("slow")
    monkeypatch.setattr(ai.httpx, "post", slow)
    started = time.perf_counter()
    with pytest.raises(ai.AIError):
        ai.extract_with_info([f"slow message {random.random()} here"], "website", [])
    assert time.perf_counter() - started < 4


def test_stage_mode_replays_the_recording_with_no_network(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(ai.httpx, "post", lambda *a, **k: pytest.fail("the network must not be touched in stage mode"))
    extraction, used, note, mode, timing = main.read_with_ai([example.MESSAGE], "website")
    assert used and mode == "recorded" and timing["ai_source"] == "cassette" and extraction.requirements


def test_a_failed_ai_falls_back_to_the_recording_then_to_rules(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(ai.httpx, "post", lambda *a, **k: (_ for _ in ()).throw(httpx.ConnectError("down")))
    assert main.read_with_ai([example.MESSAGE], "website")[3] == "recorded"
    assert main.read_with_ai(["a message nobody ever recorded, with enough words"], "website")[3] == "rules"


def test_transcribe_sends_the_file_inline_and_rejects_other_types(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    seen = {}

    def post(url, **kw):
        seen.update(kw["json"])

        class R:
            status_code = 200

            def json(self):
                return {"candidates": [{"content": {"parts": [{"text": " need a website for my shop "}]}}]}
        return R()
    monkeypatch.setattr(ai.httpx, "post", post)
    text, info = ai.transcribe(b"fake-audio-bytes" + bytes([random.randint(0, 255)]), "audio/ogg")
    assert text == "need a website for my shop"
    assert seen["contents"][0]["parts"][1]["inlineData"]["mimeType"] == "audio/ogg"
    with pytest.raises(ai.AIError):
        ai.transcribe(b"x", "application/pdf")


# ---------- estimate engine ----------
def test_knapsack_is_optimal_against_brute_force():
    import itertools
    import math
    rng = random.Random(3)
    for _ in range(150):
        items = [{"key": f"k{i}", "hours": [1, rng.randint(1, 14), 20], "weight": rng.randint(1, 15)} for i in range(rng.randint(1, 8))]
        cap = rng.randint(0, 30)
        hrs = lambda c: sum(max(1, math.ceil(i["hours"][1])) for i in c)  # noqa: E731
        best = max((c for r in range(len(items) + 1) for c in itertools.combinations(items, r) if hrs(c) <= cap),
                   key=lambda c: (sum(i["weight"] for i in c), -hrs(c)))
        got = estimate._best_subset(items, cap)
        assert sum(i["weight"] for i in items if i["key"] in got) == sum(i["weight"] for i in best)
        assert hrs([i for i in items if i["key"] in got]) <= cap


def test_every_priced_line_carries_the_clients_words():
    samples = json.load(open(os.path.join(os.path.dirname(__file__), "sample_messages.json"), encoding="utf-8"))
    for s in samples:
        plan = estimate.plan(build_brief(None, [s["text"]], s["type"]))
        for line in plan["items"]:
            if line["tier"] in ("core", "optional"):
                assert line["evidence"] and all(e["quote"].strip() for e in line["evidence"]), (s["text"], line["name"])


def test_essentials_keep_the_main_purpose_and_respect_the_budget():
    plan = estimate.plan(build_brief(None, [DENTAL], "website"))
    ess = next(p for p in plan["packages"] if p["id"] == "essentials")
    assert "booking" in ess["items"]
    easy = estimate.plan(build_brief(None, [DENTAL.replace("20000", "200000")], "website"))
    assert all(p["fit"] == "fits" for p in easy["packages"])
    for p in easy["packages"]:
        assert p["cost"][1] <= 200000


def test_unknown_requests_are_listed_as_unpriced_never_guessed():
    e = ext({"text": "A drone video tour", "quote": "a drone video tour", "covers": ["features"]})
    plan = estimate.plan(build_brief(e, ["I need a website with a drone video tour for my resort."], "website", ai_used=True))
    assert any("drone" in u["quote"] for u in plan["unpriced"])


def test_a_budget_in_another_currency_is_not_compared():
    plan = estimate.plan(build_brief(None, ["I need a website for my shop. Budget is $800."], "website"))
    assert not plan["budget"]["usable"] and all(p["fit"] == "unknown" for p in plan["packages"])


# ---------- flight recorder ----------
def test_trace_chain_detects_any_change():
    p = make()
    assert trace.verify(p["trace"])["ok"] and len(p["trace"]) >= 8
    p["trace"][3]["summary"] = {"verified": 99}
    bad = trace.verify(p["trace"])
    assert not bad["ok"] and bad["broken_at"] == 4


def test_trace_stores_no_floats():
    assert trace._clean({"a": 600.0, "b": 0.123, "c": [1.0]}) == {"a": 600, "b": "0.12", "c": [1]}


# ---------- agent plan ----------
def steps(p, changes=None):
    return {s["id"]: s for s in agent.agenda(p, changes)}


def test_agent_plan_follows_the_state_of_the_project():
    p = make()
    s = steps(p)
    assert s["publish"]["status"] == "you" and s["sign"]["status"] == "client" and "watch" not in s
    P.set_estimate(p, published=True)
    assert steps(p)["package"]["status"] == "client"
    P.choose_package(p, "essentials")
    P.sign(p, "Meera Shah")
    s = steps(p)
    assert s["sign"]["status"] == "done" and s["watch"]["status"] == "watching"


def test_agent_queues_a_priced_change_order_after_signoff():
    p = make()
    P.sign(p, "Meera Shah")
    P.add_reply(p, "I also want a gallery of our clinic photos.",
                ext({"text": "Photo gallery", "quote": "a gallery of our clinic photos", "covers": ["features"]}), True)
    v = P.view(p, "edit")
    assert steps(p, v["scope_changes"])["change"]["status"] == "you"
    pricing = v["scope_changes"]["pricing"]
    assert pricing["items"] and pricing["items"][0]["key"] == "gallery"
    assert "about ₹" in v["scope_changes"]["message_en"] and "working day" in v["scope_changes"]["message_en"]


# ---------- packages, sealing, replay ----------
def test_client_must_choose_a_package_when_prices_are_published():
    p = make()
    P.set_estimate(p, published=True)
    with pytest.raises(P.ProjectError):
        P.sign(p, "Meera Shah")
    P.choose_package(p, "recommended")
    rec = P.sign(p, "Meera Shah")
    assert rec["package"] == "Recommended"
    out = P.verify(rec["fingerprint"])
    assert out["intact"] and out["agent_log_intact"] and out["package"] == "Recommended"


def test_changing_the_price_after_a_choice_clears_the_choice():
    p = make()
    P.set_estimate(p, published=True)
    P.choose_package(p, "essentials")
    P.set_estimate(p, rate=900)
    assert p["versions"][-1]["package_choice"] is None


def test_the_client_never_sees_hours_rate_or_formula():
    p = make()
    P.set_estimate(p, published=True)
    est = P.view(p, "client")["estimate"]
    text = json.dumps(est)
    assert "formula" not in text and '"rate"' not in text and '"hours"' not in text and est["packages"]
    assert "estimate" not in P.view(p, "view")


def test_editing_the_agent_log_after_signing_is_caught():
    p = make()
    rec = P.sign(p, "Meera Shah")
    from backend.app import store
    stored = store.get(p["id"])
    stored["trace"][2]["summary"] = {"verified": 99}
    store.put(stored)
    assert P.verify(rec["fingerprint"])["agent_log_intact"] is False


def test_a_proof_pack_replays_offline_and_catches_tampering():
    p = P.create("website", [example.MESSAGE], example.EXTRACTION, True)
    P.set_estimate(p, published=True)
    P.choose_package(p, "recommended")
    P.sign(p, "Meera Shah")
    pack = json.loads(json.dumps(P.proof_pack(p)))
    assert all(ok for ok, _ in replay.check(pack)), replay.check(pack)
    pack["versions"][0]["messages"][0] += " Also free delivery."
    assert not all(ok for ok, _ in replay.check(pack))


# ---------- API ----------
@pytest.fixture()
def client():
    from fastapi.testclient import TestClient
    return TestClient(main.app)


def test_preview_is_instant_and_saves_nothing(client):
    started = time.perf_counter()
    r = client.post("/api/preview", json={"project_type": "website", "message": DENTAL})
    assert r.status_code == 200 and time.perf_counter() - started < 0.5
    body = r.json()
    assert body["brief"]["confirmed"] and body["estimate"]["packages"] and "tokens" not in body
    assert client.post("/api/preview", json={"message": "  "}).json()["brief"] is None


def sse_events(response):
    name, out = None, []
    for line in response.iter_lines():
        if line.startswith("event:"):
            name = line.split(":", 1)[1].strip()
        elif line.startswith("data:"):
            out.append((name, json.loads(line.split(":", 1)[1])))
    return out


def test_stream_sends_the_rule_brief_first_then_the_refined_one(client):
    with client.stream("POST", "/api/analyze/stream", json={"project_type": "website", "messages": [DENTAL]}) as r:
        events = sse_events(r)
    names = [n for n, _ in events]
    assert names == ["project", "project", "done"]
    first, last = events[0][1], events[1][1]
    assert first["refining"] is True and last["refining"] is False
    assert first["tokens"]["edit"] == last["tokens"]["edit"] and first["timing"]["first_paint_ms"] < 2000


def test_role_rules_for_estimate_and_package(client):
    t = client.post("/api/analyze", json={"project_type": "website", "messages": [DENTAL]}).json()["tokens"]
    assert client.post(f"/api/p/{t['client']}/estimate", json={"published": True}).status_code == 403
    assert client.post(f"/api/p/{t['edit']}/package", json={"package_id": "essentials"}).status_code == 403
    assert client.post(f"/api/p/{t['client']}/package", json={"package_id": "essentials"}).status_code == 409
    assert client.post(f"/api/p/{t['edit']}/estimate", json={"published": True, "rate": 700}).status_code == 200
    assert client.post(f"/api/p/{t['client']}/package", json={"package_id": "essentials"}).status_code == 200
    assert client.post(f"/api/p/{t['edit']}/estimate", json={"rate": 5}).status_code == 422


def test_transcribe_endpoint_and_proof_pack_download(client, monkeypatch):
    assert client.post("/api/transcribe", content=b"abc", headers={"content-type": "audio/ogg"}).status_code == 422
    monkeypatch.setattr(ai, "transcribe", lambda data, mime: ("I need a website for my shop", {"source": "live", "ms": 5, "model": "m"}))
    r = client.post("/api/transcribe", content=b"abc", headers={"content-type": "audio/ogg"})
    assert r.status_code == 200 and r.json()["text"].startswith("I need")
    t = client.post("/api/analyze", json={"project_type": "website", "messages": [DENTAL], "sources": ["voice"]}).json()
    assert t["brief"]["sources"] == ["voice"]
    pack = client.get(f"/api/p/{t['tokens']['view']}/proof").json()
    assert pack["trace"] and pack["versions"][0]["sources"] == ["voice"]


# ---------- Hinglish, the live demo path ----------
REPLAY = ("Hi bhaiya, mujhe apni bakery ke liye ek website chahiye. Modern aur clean dikhni chahiye, aur customers online order kar sakein. "
          "Anniversary sale se pehle live chahiye. Budget around 20k hai. Payment nahi chahiye.")


def test_the_hinglish_voice_note_is_read_correctly_with_no_ai():
    b = build_brief(None, [REPLAY], "website")
    quotes = [i["quote"] for i in b["confirmed"]]
    assert "apni bakery ke liye ek website chahiye" in quotes and "Modern aur clean" in quotes and "online order" in quotes
    assert b["coverage"]["goal"] == "answered" and b["coverage"]["deadline"] == "partial" and b["coverage"]["budget"] == "partial"
    assert [i["quote"] for i in b["excluded"]] == ["Payment"] and b["coverage"]["payments"] == "answered"
    assert any("anniversary" in i["quote"].lower() for i in b["confirmed"])


def test_abhi_in_a_budget_sentence_is_not_urgency():
    b = build_brief(None, ["website chahiye for my kirana shop. Budget abhi decide nahi hai."], "website")
    assert b["coverage"]["deadline"] == "missing" and b["coverage"]["budget"] == "partial"


def test_a_recording_says_where_it_came_from(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "1")
    note = main.read_with_ai([example.MESSAGE], "website")[2]
    assert "hand-written" in note and "not a live AI run" in note
