# Final round pitch guide (3 minutes)

## The one sentence
Scopeline turns a client's voice note into a brief, a price and an approval the client signs, and nothing the AI invents can get in.

## Why this beats "an AI summarises the message"

| What most finalists will show | What you show |
|---|---|
| Paste a message, get a summary | The brief builds **live while the client speaks**, with their exact words highlighted |
| AI lists "missing details" | Plain code proves every quote, catches "payment nahi chahiye", and refuses to call "20k" or "before the sale" a full answer |
| A chat window | A **Scope Agent** that plans, says who owns each step, and keeps a hash-chained flight recorder |
| No money | **Budget Negotiator**: three packages fitted to the client's budget, every line tied to their words |
| Ends at "here are your questions" | The client scans a QR, chooses a package and signs on their phone. You see it happen live |
| "Trust us" | A proof pack that **replays offline** and fails if one word changes |

## Before you walk on (2 minutes)
- Laptop: app running with `DEMO_MODE=1` and your recordings (README, "Before you go on stage"). Home page open.
- Phone: camera ready. Second browser tab on the laptop: same project link, as a spare.
- Open the link once so the free server is awake. Mic permission is not needed: you will use **Replay**.

## Script (say it, then do it)

**0:00 to 0:30 THE HOOK (no clicking until 0:25)**
- 0:00 "Every freelancer in India has lived this. A client sends a voice note: *bhaiya, ek website chahiye, budget around 20k, sale se pehle.*"
- 0:10 "You say yes. Three weeks later you are arguing about what was promised, and the AI summary you used has things the client never said."
- 0:18 "A summary an AI can invent is worthless in a dispute. So we built the first brief the client **signs**, where nothing invented can get in."
- 0:25 **Click Replay a voice note.** "Watch."

**0:30 to 2:00 THE LIVE MAGIC MOMENT**
- 0:30 The text types itself and the right side fills in. "No AI here. Plain code, about 20 milliseconds, nothing saved. Green is what the client clearly said."
- 0:40 Point at the rose highlights and the struck-through *Payment*. "Rose: said, but not enough to start. *Around 20k*, no currency. *Before the sale*, not a date. And *payment nahi chahiye* is a **no**. We record it as a no, not a feature."
- 0:50 **Click Create the brief.** "First brief on screen in about 60 milliseconds. The chip says the AI is still refining, and a moment later its reading replaces this one."
- 1:00 **Brief tab: click a green item.** The client's words light up. "Every line points at their own words."
- 1:08 **Estimate tab.** "Their ₹20,000 is the dashed line. Essentials fits. Online ordering is what makes this ₹26,000, and here is the client's own sentence that says so. *Payment nahi chahiye* saved them ₹8,280."
- 1:22 **Click Publish packages to the client. Ask tab.** "Judge, would you be the client? Scan this."
- 1:30 The judge's phone shows packages in the client's words. They choose, tick, type a name, approve. **Your screen updates by itself**: opened, responded, signed.
- 1:50 **Agent tab. Click Check the whole recorder in my browser.** "Every action the agent took is chained. Your browser just recomputed every hash. Edit one event and it breaks."

**2:00 to 2:45 THE TECHNICAL MOAT (15 seconds each)**
- 2:00 **Proof tab, type a fake claim**: client wrote *We don't need online payments*, claim *wants online payments*. **Judge it: blocked.** "AI proposes, code proves. We threw 416 fake AI claims at it. Zero reached Confirmed."
- 2:15 "The AI only reads. Pricing, planning and sealing are deterministic, so the proof pack replays offline: one command, *all checks passed*. Change one word, it fails."
- 2:30 "Slow Wi-Fi or a rate limit? The first brief is plain code, so it never waits for the AI. A breaker, a cache and recorded runs cover the rest. 68 backend tests and 28 screen tests."

**2:45 to 3:00 THE CLOSER**
- 2:45 "Other tools ask: *did the AI understand?*"
- 2:52 "We ask: *can the client prove they said it?*"
- 2:56 "Scopeline. Briefs you can sign, and prove." Stop talking.

## When something breaks (practise one of these)

| What fails | What you do |
|---|---|
| Venue Wi-Fi dies | Run locally with `DEMO_MODE=1`. The brief never needed the AI. Share your phone hotspot |
| The AI is slow or rate-limited | Nothing. The brief is already on screen; the breaker and recordings take over. Say "that is the point" |
| QR scan fails or phone cannot reach the page | Click **Preview as the client**, say "this is the client's phone", continue |
| Mic is blocked or noisy | You never needed it: Replay is the plan, the mic is a bonus |
| Laptop browser crashes | Switch to the spare tab with the same link. The project is saved |
| You run out of time | Skip the proof tab, keep the closer. Never skip the closer |

## The three hardest questions

**1. "Is this really agentic, or rules with an LLM bolted on?"**
Both, on purpose. The LLM does the one thing rules cannot: read messy Hinglish. Anything that touches money or scope is deterministic code, because non-determinism is a liability when someone signs a price. The agent is not a chat window. It keeps a plan, runs the safe steps itself (verify, resolve budget and dates, score, price, draft questions, price a change order), queues the human steps with a named owner, and re-plans on every event. Each step is in a hash-chained recorder that replays offline. We would rather ship an agent you can audit than one you have to trust. The planner is one module, so swapping in an LLM that picks tools would keep the same recorder and the same human checkpoints.

**2. "Your prices are made up. Why would a freelancer trust them?"**
They should not trust our numbers, and we do not ask them to. The hours and the rate are the freelancer's own, editable data. We show the formula. Every line cites the client's words. A request with no rule is listed as *not priced*, never guessed. What we sell is not an oracle, it is the budget conversation made evidence-based: *your ₹20k covers this; adding that costs ₹X because you wrote "…"*. Next step: calibrate hours from the freelancer's own past projects, estimate against actual.

**3. "What is the trust model? Is the signature legal, can the client lie, who sees my data?"**
It is a receipt, not a legal e-signature: a typed name, a timestamp and a SHA-256 fingerprint over the messages, the scope, the package and the agent log. The fingerprint is printed on the PDF so both sides hold a copy. Because our server stores the records, tamper-evidence is relative to those copies, and anchoring the fingerprint outside the server is our next step. Access is three secret links with roles enforced on the server, no accounts, nothing indexed. If a client lies, we have what they said in their own words, and a voice transcript is flagged and checked by a person. We are not replacing a contract. We are making "what did we agree?" answerable in ten seconds.

## Numbers you can say (all re-runnable, README Step 5)
- First brief on screen: about 60 ms, even against a 4-second AI
- Live preview: about 20 ms round trip
- 416 fake AI claims, 0 reached Confirmed
- 11 of 11 live attacks blocked
- 68 backend tests, 28 screen tests

Say "on our own 30 test messages", never "in general". Say "indicative prices from an editable rate card". Say "agentic workflow with human checkpoints", not "autonomous AI".

## If asked about the business (hypothesis, say it as one)
Free for solo freelancers to create briefs; agencies pay for team seats, shared rate cards and a client approval history. The wedge is WhatsApp-first freelancers in India, where scope is agreed in voice notes.
