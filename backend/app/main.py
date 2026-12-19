"""The web server. Run with:  uvicorn backend.app.main:app --reload"""
import asyncio
import json
import time
from collections import defaultdict, deque
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import ai, estimate, example, project as P, selftest
from .brief import build_brief, load_checklist
from .models import (AnalyzeRequest, AnswersRequest, DecisionsRequest, EstimateRequest, PackageRequest, PreviewRequest,
                     ProofRequest, ReplyRequest, SignoffRequest)
from .pdf import make_pdf
from .verify import normalise

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env", encoding="utf-8-sig")

app = FastAPI(title="Scopeline", docs_url=None, redoc_url=None)
recent_calls = defaultdict(deque)

STARTER_QUESTIONS = [
    "What do you want the website or app to do?",
    "Who is it for, and what should they be able to do?",
    "Do you have a date or a budget in mind?",
]


@app.middleware("http")
async def safe_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Referrer-Policy"] = "no-referrer"  # secret links must not leak to other sites
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def friendly_validation(_: Request, exc: RequestValidationError):
    message = exc.errors()[0]["msg"].replace("Value error, ", "")
    return JSONResponse({"detail": message}, status_code=422)


@app.exception_handler(P.ProjectError)
async def project_error(_: Request, exc: P.ProjectError):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


def limit(request: Request, bucket: str, per_minute: int):
    """Protect the free AI quota and the server: a few requests per minute per visitor."""
    host = request.client.host if request.client else "unknown"
    visitor = request.headers.get("x-forwarded-for", host).split(",")[-1].strip()
    calls, now = recent_calls[(bucket, visitor)], time.time()
    while calls and now - calls[0] > 60:
        calls.popleft()
    if len(calls) >= per_minute:
        raise HTTPException(429, "Too many requests. Please wait a minute.")
    calls.append(now)


def base_url(request: Request) -> str:
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    return f"{proto}://{request.headers.get('host', request.url.netloc)}"


def read_with_ai(messages, project_type, asked=()):
    """Returns (extraction or None, ai_used, note, mode, timing). The rule engine always backs it up."""
    started = time.perf_counter()
    timing = {"ai_source": "none", "ai_ms": 0}

    def done(extraction, used, note, mode, source):
        timing.update(ai_source=source, ai_ms=round((time.perf_counter() - started) * 1000))
        return extraction, used, note, mode, timing

    if ai.demo_mode():  # stage mode: recorded runs first, so Wi-Fi and rate limits cannot matter
        recorded = ai.cassette_lookup(messages, project_type)
        if recorded:
            return done(recorded, True, f"Stage mode: replaying a recording ({ai.cassette_source(messages, project_type)}).", "recorded", "cassette")
    if not ai.is_configured():
        return done(None, False, "No AI key is set, so the offline rule engine did the reading.", "rules", "none")
    try:
        extraction, meta = ai.extract_with_info(messages, project_type, load_checklist(project_type), asked)
        timing.update(ai_source=meta["source"], ai_ms=meta["ms"], ai_model=meta["model"] or "")
        return extraction, True, "", None, timing
    except ai.AIError as exc:
        recorded = ai.cassette_lookup(messages, project_type)
        if recorded:
            return done(recorded, True, f"The live AI was unavailable, so this replays a recording ({ai.cassette_source(messages, project_type)}).", "recorded", "cassette")
        return done(None, False, f"{exc} The offline rule engine did the reading instead.", "rules", "none")


def too_short(messages):
    if len(" ".join(messages).split()) < 6:
        return JSONResponse({"detail": "That is too short to make a brief. Ask the client these first, then paste their answer.",
                             "starter_questions": STARTER_QUESTIONS}, status_code=422)
    return None


def sse(name, data) -> str:
    return f"event: {name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/status")
def status():
    return {"ai": ai.is_configured(), "demo_mode": ai.demo_mode(), "breaker": ai.BREAKER.state()}


@app.get("/api/examples")
def examples():
    return example.EXAMPLES


@app.get("/api/selftest")
def run_selftest(request: Request):
    limit(request, "selftest", 30)
    return selftest.run()


@app.post("/api/proof")
def proof(body: ProofRequest, request: Request):
    limit(request, "proof", 60)
    return selftest.check_claim([body.message], body.claim, body.quote, body.polarity)


@app.post("/api/preview")
def preview(body: PreviewRequest, request: Request):
    """The brief as the client types or speaks. Rule engine only, nothing saved, answers in milliseconds."""
    limit(request, "preview", 300)
    text = body.message.strip()
    if not text:
        return {"brief": None, "estimate": None, "ms": 0}
    started = time.perf_counter()
    brief = build_brief(None, [text], body.project_type)
    return {"brief": brief, "estimate": estimate.plan(brief), "ms": round((time.perf_counter() - started) * 1000)}


@app.post("/api/transcribe")
async def transcribe(request: Request):
    """A voice note or a chat screenshot becomes text. The raw bytes are the body, so no extra library is needed."""
    limit(request, "transcribe", 6)
    if int(request.headers.get("content-length", "0") or 0) > 9 * 1024 * 1024:
        raise HTTPException(413, "That file is too big. Please keep it under 8 MB.")
    data = await request.body()
    try:
        text, info = await asyncio.to_thread(ai.transcribe, data, request.headers.get("content-type", ""))
    except ai.AIError as exc:
        raise HTTPException(422, str(exc))
    return {"text": text, **info}


@app.post("/api/analyze")
def analyze(body: AnalyzeRequest, request: Request):
    short = too_short(body.messages)
    if short:
        return short
    limit(request, "analyze", 10)
    extraction, used, note, mode, timing = read_with_ai(body.messages, body.project_type)
    created = P.create(body.project_type, body.messages, extraction, used, note, mode, body.sources, timing)
    return P.view(created, "edit")


@app.post("/api/analyze/stream")
async def analyze_stream(body: AnalyzeRequest, request: Request):
    """Instant, then smarter: the rule-engine brief is sent at once; the AI's reading follows and replaces it."""
    short = too_short(body.messages)
    if short:
        return short
    limit(request, "analyze", 10)

    async def events():
        started = time.perf_counter()
        created = await asyncio.to_thread(P.create, body.project_type, body.messages, None, False,
                                          "AI is refining this brief…", "rules", body.sources, {}, True)
        first = P.view(created, "edit")
        first["timing"] = {**first["timing"], "first_paint_ms": round((time.perf_counter() - started) * 1000)}
        yield sse("project", first)
        try:
            extraction, used, note, mode, timing = await asyncio.to_thread(read_with_ai, body.messages, body.project_type)
        except Exception:  # whatever happens, the rule-engine brief stands
            extraction, used, note, mode, timing = None, False, "The AI step failed. The rule engine's brief stands.", "rules", {}
        updated = await asyncio.to_thread(P.upgrade, created["id"], extraction, used, note, mode, timing)
        final = P.view(updated, "edit")
        final["timing"] = {**final["timing"], "first_paint_ms": first["timing"]["first_paint_ms"]}
        yield sse("project", final)
        yield sse("done", {"ms": round((time.perf_counter() - started) * 1000)})

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@app.get("/api/p/{token}")
def read_project(token: str):
    found, role = P.open_project(token)
    if role == "client" and not any(e["type"] == "client_opened" for e in found["events"]):
        P._event(found, "client_opened", "client", "The client opened their link")
        P.store.put(found)
    return P.view(found, role)


@app.post("/api/p/{token}/reply")
def add_reply(token: str, body: ReplyRequest, request: Request):
    found, role = P.open_project(token)
    P.need(role, "edit")
    limit(request, "analyze", 10)
    cur = found["versions"][-1]
    asked = [(m["id"], m["question"]) for m in cur["brief"]["missing"]]
    messages = [*cur["messages"], body.message]
    extraction, used, note, mode, timing = read_with_ai(messages, found["project_type"], asked)
    P.add_reply(found, body.message, extraction, used, note, mode, body.source, timing)
    return P.view(found, role)


@app.post("/api/p/{token}/answers")
def save_answers(token: str, body: AnswersRequest, request: Request):
    found, role = P.open_project(token)
    P.need(role, "edit", "client")
    limit(request, "write", 30)
    P.save_answers(found, body.answers, "client" if role == "client" else "developer")
    return P.view(found, role)


@app.post("/api/p/{token}/assumptions")
def save_decisions(token: str, body: DecisionsRequest, request: Request):
    found, role = P.open_project(token)
    P.need(role, "edit", "client")
    limit(request, "write", 30)
    P.save_decisions(found, body.decisions, body.comments, "client" if role == "client" else "developer")
    return P.view(found, role)


@app.post("/api/p/{token}/estimate")
def save_estimate(token: str, body: EstimateRequest, request: Request):
    found, role = P.open_project(token)
    P.need(role, "edit")
    limit(request, "write", 30)
    P.set_estimate(found, body.rate, body.buffer, body.hours_per_day, body.published)
    return P.view(found, role)


@app.post("/api/p/{token}/package")
def choose_package(token: str, body: PackageRequest, request: Request):
    found, role = P.open_project(token)
    P.need(role, "client")
    limit(request, "write", 30)
    P.choose_package(found, body.package_id)
    return P.view(found, role)


@app.get("/api/p/{token}/proof")
def proof_pack(token: str):
    found, _ = P.open_project(token)
    return Response(json.dumps(P.proof_pack(found), ensure_ascii=False, indent=1), media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="scopeline-proof-pack.json"'})


@app.post("/api/p/{token}/signoff")
def sign(token: str, body: SignoffRequest, request: Request):
    found, role = P.open_project(token)
    P.need(role, "client")
    limit(request, "write", 10)
    if not body.agree:
        raise HTTPException(422, "Please tick the box to confirm you agree.")
    P.sign(found, body.name)
    return P.view(found, role)


@app.get("/api/p/{token}/pdf")
def read_pdf(token: str, request: Request):
    found, role = P.open_project(token)
    cur = found["versions"][-1]
    data = make_pdf(cur["brief"], cur["sealed"], base_url(request), cur.get("package_choice"))
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="scopeline-brief.pdf"'})


@app.get("/api/verify/{fingerprint}")
def verify(fingerprint: str, request: Request):
    limit(request, "verify", 30)
    if len(fingerprint) != 64 or any(c not in "0123456789abcdef" for c in fingerprint):
        return {"found": False}
    return P.verify(fingerprint)


# the built website (made by "npm run build" inside the frontend folder)
app.mount("/", StaticFiles(directory=ROOT / "backend" / "static", html=True), name="site")
