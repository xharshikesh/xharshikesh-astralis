# Scopeline: final round guide (follow in order)

You do not need to type any code. It is all in this folder.
Press `Ctrl + Shift + V` in VS Code to read this file nicely.

## What is new for the final round

Three upgrades that no "AI summarises a message" entry will have, plus a layer that stops the demo from failing.

| Upgrade | What the judge sees | Where it lives |
|---|---|---|
| **1. The brief writes itself while the client talks** | Speak (Chrome/Edge), replay a Hinglish voice note, or upload a real voice note or WhatsApp screenshot. The brief, the highlights, the readiness meter and a forming price update live, in about 20 ms, with no AI and nothing saved | `Capture.jsx`, `LivePreview.jsx`, `/api/preview`, `/api/transcribe` |
| **2. Budget Negotiator** | Three packages built from the client's own words and fitted to their stated budget. Every priced line carries the quote that justifies it. The client opens a link (or scans a QR code), chooses a package and signs. After signing, a new request becomes a **priced** change order | `estimate.py`, `ratecard.json`, `Estimate.jsx`, `Client.jsx` |
| **3. Scope Agent with a flight recorder** | Mission control shows what the agent did itself, what needs you and what needs the client. Every action is hash-chained; one click recomputes the whole chain **in the browser**. A downloadable proof pack replays **offline** with no server and no AI | `agent.py`, `trace.py`, `Agent.jsx`, `backend/tools/replay.py` |
| **Demo-proofing** | The first brief appears in about 60 ms even when the AI takes 4 seconds, then the AI's reading replaces it. A circuit breaker, a time budget, an answer cache and recorded AI runs mean slow Wi-Fi or a rate limit cannot stop you | `ai.py`, `/api/analyze/stream`, `DEMO_MODE` |

Numbers measured here (re-run them yourself, see Step 5): first brief on screen 61 ms against a 4 s AI; live preview 18 ms round trip; 0 of 416 fake AI claims reached Confirmed; 68 Python tests and 28 screen tests pass.

## Before you go on stage (do this once, 10 minutes)

1. Put your key in `.env` (Step 3). Run the app (Step 4).
2. **Record your demo.** In a second terminal run `python -m backend.tools.record_cassette` (Mac: `.venv/bin/python -m ...`). It runs the real AI on the demo messages and saves its answers to `backend/demo/cassettes.json`. Commit that file.
3. On the stage laptop add `DEMO_MODE=1` to `.env`. The app now replays the recorded AI answers instantly, even with no internet. The Proof tab says plainly that it is a recording. Messages you did not record still work, using the live AI or the rule engine.
4. Rehearse the QR step on the real network. The judge's phone must be able to reach the page you show. Use the deployed Render link, or run locally and share a hotspot.
5. Read `PITCH.md` out loud twice with a timer.

## Earlier upgrades (Round 2)

| New | Why a judge cares |
|---|---|
| **Evidence highlighter**: the client's messages sit beside the brief. Click a line and its exact words light up (and the other way round) | You can see the proof, not just read a claim |
| **Two-key confirmation**: code also checks "don't need", "maybe", "later", "nahi chahiye", "shayad", "baad mein" | The AI cannot turn a "no" into a requirement |
| **Rule engine with no AI**: a second reader that works offline and cross-checks the AI ("2 checks agree") | The demo survives an AI outage or an empty free quota |
| **Budget and date logic in plain code**: "20k" and "before the sale" stay open, with a sharper follow-up question | The AI is too eager to call vague things answered |
| **Explicit "Not included"** list when the client says no | Ends "but you said no blog" disputes |
| **Client link**: the client answers, approves guesses and signs in their own page | Closes the loop. Both sides agree, not just you |
| **Sealed approval**: a SHA-256 fingerprint anyone can re-check (the Verify page recomputes it in the browser) | Proof of what was agreed and when |
| **Scope-creep guard**: after sign-off, new asks are flagged as a change request with a ready-to-send message | Fixes the "unpaid extra revisions" pain in your own problem statement |
| **Versions, "what changed", conflicts** | Handles clients who change their mind |
| **Readiness meter** (Don't quote yet / Rough estimate / Ready) and impact tags (cost, timeline, scope) | Your Round 1 promise: gaps ranked by impact |
| **Hinglish** questions, plus WhatsApp, email and plain copy and an "Open in WhatsApp" button | Built for how Indian freelancers really work |
| **Try to fool it** page: 11 live attacks plus a box where you invent your own fake AI claim | Judges can test the guard themselves |
| 30 labelled messages, an adversarial test harness, 68 Python tests and 28 screen tests | Numbers you can quote, and can re-run in front of them |

## How this build matches your Round 1 plan

| Round 1 plan item | Status |
|---|---|
| Message and thread input box | Done. Paste the first message, then paste each client reply into the same thread |
| AI extraction with exact quotes | Done (`ai.py`) |
| Deterministic quote verification in Python | Done (`verify.py`), now also checks "no", "maybe", "later" |
| Three-part brief: Confirmed, Assumed, Missing | Done, plus a "Not included" list when the client says no |
| Priority-ranked checklists for websites and web apps, as editable data files | Done (`backend/app/checklists/*.json`), now with cost, timeline and scope tags |
| Ranked client question list with one-click copy | Done (English, Hinglish, WhatsApp, email, plain) |
| Draft definition of done | Done, each line traceable to a client quote or a standard check |
| PDF export and shareable link | Done (read-only link and client link) |
| Extra: re-brief mode when the client replies | Done, with a "what changed" view |
| Extra: conflict flags | Done (budget and launch date) |
| Extra: interactive client link | Done (answer, approve, sign) |
| Extra: saved brief history | Done (recent briefs on the home page, kept in the browser) |
| About 30 test messages with expected outputs | Done (`backend/tests/sample_messages.json`) |
| Target: zero unsupported items in Confirmed | Measured by `python -m backend.tests.adversarial` |

**Beyond your plan:** an offline rule engine, the sealed sign-off fingerprint, change-request detection, and the "Try to fool it" page.

**Your plan said you would NOT build these. Here is how this build treats them:**
- User accounts: not built. Access is by secret link.
- WhatsApp or Gmail integration: not built. There is only an "Open in WhatsApp" link that pre-fills a message.
- Automated price quotes: not built.
- Legal contracts: not built. The sign-off is a receipt, not a contract.
- Multi-language support: **partly built, against your plan.** Questions can be sent in Hinglish. If your Round 2 rules or judges expect version one to stay English-only, tell them it is an optional extra. It is a switch on the Ask tab and does not change the rest.

## Step 1: Install (once)

1. **Python 3.13** from https://www.python.org/downloads/ . On the first screen tick **"Add python.exe to PATH"**.
2. **VS Code** from https://code.visualstudio.com/
3. **Git** from https://git-scm.com/downloads (keep all default options).

Restart your computer after installing.

## Step 2: Open the project

1. Right-click the ZIP and choose **Extract All**.
2. In VS Code: **File > Open Folder** and pick the `scopeline` folder. You must see `README.md` and `requirements.txt` directly in the left panel.
3. Open **Terminal > New Terminal**.

## Step 3: Get a free AI key (optional now)

The app works **without** a key, using the rule engine. With a key it reads messages much better.

1. Go to https://aistudio.google.com/ and sign in with Google.
2. Click **Get API key**, then **Create API key**, and copy it.
3. In VS Code, right-click `.env.example`, **Copy**, then **Paste**. Rename the copy to exactly `.env`
4. Open `.env`, replace `paste_your_key_here` with your key, and save (`Ctrl + S`).

Never share the key or send `.env` to anyone.

## Step 4: Run it on your laptop

Paste these in the terminal one line at a time. Press Enter and wait for each to finish.

**Windows**

```
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn backend.app.main:app --reload
```

**Mac**

```
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn backend.app.main:app --reload
```

Now open **http://127.0.0.1:8000** in your browser.

- The chip at the top right says **AI on** (key works) or **Rule engine only** (no key, or not found).
- Click **Bakery website**. Open the **Proof** tab to see what the AI proposed and what the code stopped.
- If a yellow note says the AI did not answer, read the terminal for the reason. The brief is still real: the rule engine made it.

To stop the app press `Ctrl + C`. Next time, run only the third line.

## Step 5: Test it

Stop the app first, then run (on Mac use `.venv/bin/python`):

```
.venv\Scripts\python -m pytest backend/tests
.venv\Scripts\python -m backend.tests.adversarial
.venv\Scripts\python -m backend.tests.evaluate
.venv\Scripts\python -m backend.tests.run_samples
```

1. `pytest` should say `68 passed`.
2. `adversarial` throws fake AI claims at the guard. It should say `Reached Confirmed wrongly: 0`.
3. `evaluate` measures the rule engine (no AI) on the 30 messages. Look at **False closures** (should be 0).
4. `run_samples` sends all 30 messages to the **real** AI and takes about 4 minutes. Read every `CONFIRMED` line: does the quote really mean that? Write down any wrong ones.

The labels in `backend/tests/sample_messages.json` were written by the person who built this version. **Aary: please review them**, because "what a human developer would say is still open" is your job in the plan.

## Step 6: Put the code on GitHub

1. Make a free account at https://github.com
2. In VS Code click the **Source Control** icon on the left (three connected dots).
3. Click **Publish to GitHub**, sign in, and choose a repository.
4. Check on GitHub that there is **no `.env` file** there.

If Git asks for your name and email, run these two lines with your own details, then try again:

```
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

## Step 7: Put it online (this is the link for the judges)

1. Sign up at https://render.com using your GitHub account.
2. **New > Web Service**, then pick your repository.
3. Fill in:

| Box | Value |
|---|---|
| Language | Python 3 |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT` |
| Instance Type | **Free** |

4. Under **Environment Variables** add:
   - `GEMINI_API_KEY` = your key
   - `GEMINI_MODEL` = `gemini-3.5-flash-lite`
5. Click **Deploy** and wait until it says **Live**. Your link is at the top.

### Step 7b: Keep share links from disappearing

The free server forgets saved files when it sleeps. Add a database:

1. In Render: **New > Postgres**, choose **Free** and the **same region** as your web service.
2. When it is ready, copy the **Internal Database URL**.
3. Open your web service, **Environment**, add `DATABASE_URL` = that URL, and save.

Render's free database expires after 30 days.

## Step 8: Check before submitting

Open your Render link on a **phone** and in a **private window**:

- [ ] Home page shows **AI on** (or you know why it says Rule engine only)
- [ ] Bakery example works; clicking a green line lights up the client's words
- [ ] "Client changes their mind" example shows a yellow conflict box
- [ ] Your own message works; Web app type works
- [ ] "hi" shows a helpful "too short" message
- [ ] Ask the client tab: Hinglish switch, Copy message, Open in WhatsApp
- [ ] **Preview as the client** opens; answering, approving and signing works
- [ ] After signing, the PDF shows the fingerprint, and the Verify page says "Genuine"
- [ ] Paste a client reply that asks for something new: a **Change request** appears in History
- [ ] The read-only link opens on another device and cannot change anything
- [ ] "Try to fool it" shows 11 of 11 blocked
- [ ] Home page: replay the voice note. The brief builds live on the right, with a forming price
- [ ] Create the brief: it appears at once, and the "AI refining…" chip clears a few seconds later
- [ ] Estimate tab: packages and the budget chart. Publish them, open the client link (or scan the QR) on a phone, choose a package, approve and sign. The developer page updates by itself
- [ ] Agent tab: "Check the whole recorder in my browser" says the chain is intact
- [ ] Download the proof pack and run `python -m backend.tools.replay scopeline-proof-pack.json`: ALL CHECKS PASSED
- [ ] Upload one real voice note and one real WhatsApp screenshot (see limit 10 below)
- [ ] Stage mode: set `DEMO_MODE=1`, switch Wi-Fi off, run the whole demo once
- [ ] Download PDF works (it shows the chosen package and the fingerprint)

**Important:** the free server sleeps after 15 minutes without visitors and takes about a minute to wake.
Open the link yourself just before judging, and tell judges this in your submission note.
Set up Step 7b (the database), or every link breaks when the server sleeps.

## Jobs for each person

| Person | Job |
|---|---|
| Harshikesh | Steps 1 to 7, run `run_samples` with the real AI, rehearse `PITCH.md` |
| Janmeet | Read `frontend/src/`, run Step 8 on different phones and browsers, and test the QR step on the real network |
| Ayush | Check the screens on a phone; list any design changes |
| Aary | Review the 30 labels in `sample_messages.json`, edit questions in `backend/app/checklists/` (including the Hinglish ones), put realistic hours and a realistic rate in `backend/app/ratecard.json`, rehearse the pitch from `PITCH.md` |

After any change: in **Source Control**, type a short message, click **Commit**, then **Sync Changes**. Render updates by itself.

## Learn this before judging

| File | What it does |
|---|---|
| `backend/app/ai.py` | Asks the AI for requirements, exact quotes and yes/no. Also the time budget, circuit breaker, cache and recordings, and voice/screenshot reading |
| `backend/app/verify.py` | **The guard.** Plain Python proves each quote exists and reads it for "no", "maybe", "later" |
| `backend/app/rules.py` | The rule engine (no AI) plus budget and date logic |
| `backend/app/brief.py` | Merges AI and rules, checks the checklist, ranks gaps, scores readiness |
| `backend/app/project.py` | Versions, the three secret links, answers, approvals, sign-off |
| `backend/app/seal.py` | The SHA-256 fingerprint of an approved brief |
| `backend/app/diff.py` | What changed, and what counts as a change request |
| `backend/app/selftest.py` | The "Try to fool it" attacks |
| `backend/app/store.py` | Saves projects (SQLite, or Postgres on Render) |
| `backend/app/estimate.py` + `ratecard.json` | Turns scope into priced packages that fit the budget. Edit the numbers in the JSON |
| `backend/app/agent.py` | The Scope Agent: plans what is done, what needs you, what needs the client |
| `backend/app/trace.py` | The flight recorder: a SHA-256 chain of every agent action |
| `backend/tools/record_cassette.py` | Records real AI answers for stage mode |
| `backend/tools/replay.py` | Rebuilds a proof pack offline and re-checks every fingerprint |
| `backend/app/pdf.py` | Makes the PDF |
| `backend/app/main.py` | The server that connects everything |
| `frontend/src/` | The screens (React + Tailwind) |

### The three links

Each project has three secret links: **developer** (everything), **client** (answer, approve, sign) and **read-only**. The server checks the link on every request. Hiding a button is not security, so the server refuses anything the link is not allowed to do.

### Honest limits (say these before a judge finds them)

1. Code proves a quote **exists** and is not negated or hedged. It cannot prove the AI **understood** it. That is why every quote is shown beside its claim.
2. Hedge, "no" and "later" detection uses word lists. A sentence in a style the lists do not know passes as confirmed. Unknown words never create requirements, but they can miss a "no".
3. The rule engine was tuned on the same 30 messages it is scored on, so its 100% is a regression check, **not** a promise about new messages. Run it on 10 fresh messages from friends to get an honest number.
4. The fingerprint is a tamper-evident receipt, not a legally binding e-signature. The signer types their name and ticks a box. Nobody verifies identity.
5. The free AI quota and the free Render server are the two biggest demo risks. The rule engine covers the first.
6. This version was tested with a simulated AI server, never with the live Gemini service (not reachable where it was built). Run `run_samples` yourself and read the output.
7. Prices come from `ratecard.json`, which holds **placeholder** hours and a placeholder rate. They are indicative. Put your own numbers in before you present prices as yours. A request with no effort rule is listed as "not priced", never guessed.
8. The "agent" is a policy-driven planner with human checkpoints. The AI is used only for reading. It never sends a message, contacts anyone or signs anything by itself, and it does not browse. Say "agentic workflow with a flight recorder", not "autonomous AI".
9. The flight recorder and the seal are stored on the same server. They make a change detectable by anyone holding a copy (the PDF shows the fingerprint), but they cannot stop whoever controls the database from rewriting both. Anchoring the fingerprint outside the server is a future step.
10. Live speech works only in Chrome or Edge, and the browser vendor's speech service hears the audio. Replay and upload work anywhere. Voice-note and screenshot reading uses the AI's audio and image input: the audio formats it accepts (WhatsApp voice notes are usually OGG) were **not** tested against the real service. The transcript is made by the AI and a person must check it: quotes are proved against the transcript, not against the audio.
11. The developer page follows the client by checking every 4 seconds (every 1.5 seconds while the AI is reading). It is fast, but it is not instant push.
12. Hinglish is handled by word lists and the AI. Text written in Devanagari script is read by the AI but not by the rule engine's keyword rules.

## 3-minute demo

See `PITCH.md` for the second-by-second script, the fallback plan and the three hardest questions. See `ARCHITECTURE.md` for the diagrams.

## Only if you want to change the screens

Install Node.js (LTS) from https://nodejs.org , then:

```
cd frontend
npm install
npm run build
```

This rebuilds the website into `backend/static`. Run the app again to see it.

## If something goes wrong

| Problem | Fix |
|---|---|
| `py` or `python` is not recognised | Reinstall Python with "Add to PATH" ticked, then restart |
| `No module named backend` | You opened the wrong folder. See Step 2 |
| "No AI key is set" | The file must be named `.env`, not `.env.txt`. Restart the app |
| "AI service returned error" | Check the key. In AI Studio see which models your key has and change `GEMINI_MODEL` |
| "Free AI limit was reached" | Wait a minute. A daily limit resets the next day |
| Render deploy fails | Open **Logs**, copy the red lines and send them for help |

## Themes (new)

A theme button sits bottom-right on every screen, including the client link. Two themes ship:

- **Professional**: clean light interface with a softly drifting background, card lift and button sheen.
- **Gamer**: neon dark with an animated grid, scan line, glowing cards and buttons, and a display font.

The choice is saved in the browser. Both respect "reduce motion" and are hidden when printing. Themes are only CSS variables in `frontend/src/index.css` (`:root[data-theme="..."]`), so adding another theme means adding one block there and one entry in `frontend/src/theme.jsx`.
