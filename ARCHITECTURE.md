# Scopeline architecture (final round)

## One picture

```
 CLIENT SIDE                              SERVER (FastAPI)                               EXTERNAL
 ------------------------------------     --------------------------------------------   ---------------
 Voice (Web Speech) ─┐                    /api/preview      ── rules.py ──► brief  (~1 ms)
 Voice/photo upload ─┼─► Capture.jsx ───► /api/transcribe   ──────────────────────────► Gemini (audio/vision)
 Typed / pasted ─────┘      │             /api/analyze/stream
                            │                  │ 1. create project from the RULE ENGINE   (first brief ~60 ms)
 LivePreview.jsx ◄── brief ─┘                  │ 2. read_with_ai():                        (runs in parallel)
 (highlights, readiness, price)                │      cassette? ─► cache? ─► breaker? ─► Gemini  (12 s budget)
                                               │ 3. upgrade(): merge AI claims               ──► verify.py PROVES every quote
 Workspace.jsx ◄── SSE: project, project ──────┘                                                  (exists? not "no"/"maybe"/"later"?)
   Brief | Ask | Estimate | Agent | History | Proof        brief.py   merge + checklist + readiness
   polls /api/p/{token} every 4 s (live)                   estimate.py  scope ► priced packages ► knapsack to the budget
                                                            agent.py     plans: done / you / client
 Client.jsx (phone, via QR)                                 trace.py     SHA-256 flight recorder
   answer · approve guesses · choose package · sign         seal.py      SHA-256 seal of what was agreed
                                                            project.py   versions, 3 secret links, roles
 Verify.jsx / Agent.jsx                                     store.py     SQLite or Postgres (+ AI cache)
   recompute hashes IN THE BROWSER                          tools/replay.py  rebuild a proof pack OFFLINE
```

## Request flow for the money shot

```mermaid
sequenceDiagram
    participant D as Developer browser
    participant S as Server
    participant R as Rule engine
    participant A as AI (Gemini)
    participant C as Client phone
    D->>S: POST /api/analyze/stream (message, sources)
    S->>R: build brief (no AI)
    S-->>D: SSE project #1 (refining=true)  ~60 ms
    par AI reads
        S->>A: extract (12 s budget, breaker, cache, cassette)
        A-->>S: claims with quotes
    end
    S->>S: verify every quote, two-key yes/no, merge, checklist
    S-->>D: SSE project #2 (refining=false)
    D->>S: POST /estimate {published:true}
    C->>S: GET /api/p/{client}   (agent logs "client_opened")
    C->>S: POST /package, /assumptions, /signoff
    S->>S: seal(brief + package + agent-log head)
    D->>S: poll /api/p/{edit}  (sees the client act, live)
    D->>S: GET /proof  → recompute the hash chain in the browser
```

## Latency budget (measured on the build machine, rule engine only unless stated)

| Step | Time |
|---|---|
| Live preview round trip (`/api/preview`) | 18 ms (server compute about 1 ms) |
| First brief on screen after pressing Create (`/api/analyze/stream`) | 61 ms |
| AI refinement lands | whenever the AI answers, capped by `AI_BUDGET_SECONDS` (12 s) |
| Same message again | instant (answer cache) |
| AI down after 3 failures | the circuit breaker answers in about 1 ms for 45 s |

## Where the trust comes from

| Layer | Guarantee | Honest limit |
|---|---|---|
| `verify.py` | A quote can be Confirmed only if the words exist in the client's message, are not negated, hedged or postponed, and the AI and the code agree on yes/no | Cannot prove the AI understood the words |
| `estimate.py` | Every priced line carries the client's words; unknown requests are "not priced" | Hours and rate are placeholders you must replace |
| `trace.py` | Each agent action is hash-chained; any edit breaks every later hash | Same server holds the data; the fingerprint on the PDF is the outside anchor |
| `seal.py` | The signed fingerprint covers messages, scope, package and the agent-log head | A typed name and a tick box, not a legal e-signature |
| `tools/replay.py` | The AI's raw answer is frozen in the proof pack, so a brief rebuilds identically offline | Needs the same engine version (checked) |

## Folder structure

```
scopeline/
├─ README.md  PITCH.md  ARCHITECTURE.md  requirements.txt  .env.example
├─ backend/
│  ├─ app/
│  │  ├─ main.py        API: preview, analyze/stream, transcribe, estimate, package, proof, verify
│  │  ├─ ai.py          the only file that talks to the AI + budget, breaker, cache, cassette
│  │  ├─ verify.py      the guard (quotes, negation, hedges, Hinglish)
│  │  ├─ rules.py       rule engine, budget and date logic
│  │  ├─ brief.py       merge, checklist, readiness, definition of done
│  │  ├─ estimate.py    packages, knapsack, change-order pricing    + ratecard.json
│  │  ├─ agent.py       plan + pipeline log          trace.py   flight recorder
│  │  ├─ project.py     versions, roles, answers, packages, sign-off, proof pack
│  │  ├─ seal.py  diff.py  selftest.py  pdf.py  store.py  models.py  example.py
│  │  └─ checklists/    website.json  webapp.json  (editable, with Hinglish questions)
│  ├─ demo/             cassettes.json (recorded AI runs)  demo_messages.json
│  ├─ tools/            record_cassette.py  replay.py
│  ├─ tests/            test_core.py  test_final.py  adversarial.py  evaluate.py  sample_messages.json  run_samples.py
│  └─ static/           the built website
└─ frontend/src/        App  Landing  Capture  LivePreview  Workspace  Brief  Ask  Estimate  Agent  History  Proof  FoolIt  Client  Verify  Transcript
```
