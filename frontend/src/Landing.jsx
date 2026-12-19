import { useEffect, useState } from "react";
import { analyze, getExamples, getStatus } from "./api.js";
import Capture from "./Capture.jsx";
import FoolIt from "./FoolIt.jsx";
import LivePreview from "./LivePreview.jsx";
import Transcript from "./Transcript.jsx";
import { Alert, Button, Card, Chip, CopyButton, Logo, cx, when } from "./ui.jsx";

const SPECIMEN =
  "Hi! I need a website for my bakery. Should look modern and clean, and customers should be able to order online. I need it live before my shop's anniversary sale. Budget is around 20k.";
const SPECIMEN_MARKS = [
  ["website for my bakery", "green"], ["modern and clean", "green"], ["order online", "green"],
  ["before my shop's anniversary sale", "rose"], ["around 20k", "rose"],
].map(([phrase, tone], n) => {
  const start = SPECIMEN.indexOf(phrase);
  return { id: `s${n}`, message: 0, start, end: start + phrase.length, tone };
});

const field = "w-full rounded-lg border border-line bg-surface p-3";

export function recent() {
  try {
    return JSON.parse(localStorage.getItem("scopeline.recent") || "[]");
  } catch {
    return [];
  }
}
export function remember(token, title) {
  try {
    const list = [{ token, title, at: new Date().toISOString() }, ...recent().filter((r) => r.token !== token)].slice(0, 8);
    localStorage.setItem("scopeline.recent", JSON.stringify(list));
  } catch {
    /* private mode: skip */
  }
}

export default function Landing({ busy, error, starter, onCreate, onOpen }) {
  const [type, setType] = useState("website");
  const [text, setText] = useState("");
  const [source, setSource] = useState("typed");
  const [examples, setExamples] = useState([]);
  const [ai, setAi] = useState(null);
  const [demo, setDemo] = useState(false);
  const past = recent();
  const startNow = () => {
    document.getElementById("create")?.scrollIntoView({ behavior: "smooth", block: "start" });
    document.getElementById("msg")?.focus({ preventScroll: true });
  };

  useEffect(() => {
    getExamples().then(setExamples).catch(() => {});
    getStatus().then((s) => { setAi(s.ai); setDemo(Boolean(s.demo_mode)); }).catch(() => {});
  }, []);

  return (
    <div className="mx-auto max-w-7xl space-y-14 p-4 md:p-10">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <a href="/" aria-label="Scopeline home" className="text-brand-deep"><Logo className="text-xl" /></a>
        <nav aria-label="Sections" className="nav-pill order-3 w-full justify-center overflow-x-auto sm:order-none sm:w-auto">
          <a href="#create" aria-current="true">Create</a>
          <a href="#how">How it works</a>
          {past.length > 0 && <a href="#recent">Recent briefs</a>}
          <a href="#fool-it">Try to fool it</a>
        </nav>
        <div className="flex items-center gap-2">
          {demo && <Chip tone="brand" title="Stage mode: recorded AI answers are replayed instantly, even with no internet">Stage mode</Chip>}
          {ai !== null && !demo && (
            <Chip tone={ai ? "green" : "amber"} title={ai ? "The AI reads messages; code proves the result" : "No AI key is set. The rule engine does the reading."}>
              {ai ? "AI on" : "Rule engine only"}
            </Chip>
          )}
          <Button onClick={startNow}>Start for free</Button>
        </div>
      </header>

      <section id="create" className="scroll-mt-4 space-y-8">
        <div className="space-y-4">
          <h1 className="max-w-4xl text-5xl font-extrabold leading-[0.98] tracking-tight md:text-7xl">
            Turn project ideas into <span className="text-accent">clear, trusted</span> delivery.
          </h1>
          <p className="max-w-2xl text-lg text-ink-soft">
            Turn a client conversation into a brief everyone understands. Scopeline separates confirmed requirements from assumptions, then keeps the proof connected to the work.
          </p>
        </div>

        <div className="grid items-stretch gap-5 lg:grid-cols-[minmax(0,4fr)_minmax(0,6.2fr)_minmax(0,4fr)]">
          <aside className="tile-dark">
            <span className="tile-icon" aria-hidden="true">✳</span>
            <h2 className="mt-10 text-2xl font-bold leading-tight">Start with the client’s own words.</h2>
            <p className="mt-4 text-white/75">Paste a message, dictate a conversation, or upload a voice note. No more guessing what they meant.</p>
            <ul className="mt-6 space-y-2 text-sm text-white/85">
              {["Type or paste a message", "Speak it (Chrome or Edge)", "Replay a Hinglish voice note", "Upload a voice note or WhatsApp screenshot"].map((t) => (
                <li key={t} className="flex items-start gap-2"><span className="text-accent" aria-hidden="true">●</span>{t}</li>
              ))}
            </ul>
          </aside>

          <Card className="space-y-3 !rounded-[1.9rem] !p-7">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="eyebrow">Create your brief</p>
                <h2 className="mt-1 text-2xl font-bold leading-tight">What does your client need?</h2>
              </div>
              <span className="step-chip">{text.trim() ? "02 / Preview" : "01 / Capture"}</span>
            </div>
            <label htmlFor="msg" className="block pt-2 font-semibold">The client’s message</label>
            <textarea id="msg" className={cx(field, "font-serif")} rows={6} maxLength={8000} placeholder="Paste the client's message, speak it, or upload their voice note…" value={text} onChange={(e) => setText(e.target.value)} />
            <Capture text={text} setText={setText} setSource={setSource} disabled={busy} />
            <div className="flex flex-wrap items-center gap-3">
              <div role="group" aria-label="Project type" className="inline-flex rounded-full border border-line bg-paper p-0.5">
                {[["website", "Website"], ["webapp", "Web app"]].map(([v, n]) => (
                  <button key={v} type="button" aria-pressed={type === v} onClick={() => setType(v)} className={cx("rounded-full px-3 py-1.5 text-sm font-semibold", type === v ? "bg-surface text-brand-deep shadow-sm" : "text-ink-soft")}>{n}</button>
                ))}
              </div>
              <Button disabled={busy || !text.trim()} onClick={() => onCreate(type, [text], [source])}>Create the brief</Button>
            </div>
            <p className="text-xs text-ink-soft">Demo tool: messages go to an AI service and are stored so links work. Please do not paste private details.</p>
            {examples.length > 0 && (
              <div className="border-t border-line pt-3">
                <p className="mb-2 text-sm font-semibold">Or start from an example (works with or without AI)</p>
                <div className="flex flex-wrap gap-2">
                  {examples.map((e) => (
                    <Button key={e.id} variant="quiet" disabled={busy} onClick={() => onCreate(e.type, e.messages, e.messages.map(() => "typed"))}>{e.label}</Button>
                  ))}
                </div>
              </div>
            )}
          </Card>

          <aside className="tile-soft">
            <span className="tile-icon tile-icon-light" aria-hidden="true">✓</span>
            <h2 className="mt-10 text-2xl font-bold leading-tight">Know what is real before work begins.</h2>
            <p className="mt-4 text-ink-soft">Confirmed details are linked to the original message. Missing information stays visible, not silently invented.</p>
            <div className="mt-6 flex flex-wrap gap-2">
              <Chip tone="green">Confirmed</Chip>
              <Chip tone="amber">Assumed</Chip>
              <Chip tone="rose">Missing</Chip>
              <Chip tone="slate">Not included</Chip>
            </div>
          </aside>
        </div>

        {busy && <p role="status" className="animate-pulse font-medium">Reading the message… the AI can take up to a minute.</p>}
        {error && (
          <div className="space-y-2">
            <Alert>{error}</Alert>
            {starter && (
              <Card>
                <p className="mb-2 font-semibold">Send the client these first:</p>
                <ol className="list-decimal space-y-1 pl-5">{starter.map((q) => <li key={q}>{q}</li>)}</ol>
                <div className="mt-3"><CopyButton label="Copy questions" text={starter.map((q, i) => `${i + 1}. ${q}`).join("\n")} /></div>
              </Card>
            )}
          </div>
        )}

        <div className="space-y-3">
          {text.trim() ? (
            <LivePreview text={text} type={type} />
          ) : (
            <figure className="grid items-center gap-4 md:grid-cols-[minmax(0,6fr)_minmax(0,5fr)]">
              <Transcript messages={[SPECIMEN]} marks={SPECIMEN_MARKS} />
              <figcaption className="text-sm text-ink-soft">
                <span className="mark" data-tone="green">Green</span> the client clearly said it.{" "}
                <span className="mark" data-tone="rose">Rose</span> they said it, but not enough to start: no date, no currency. Start typing or speaking and this fills in live.
              </figcaption>
            </figure>
          )}
        </div>
      </section>

      <section id="how" className="grid scroll-mt-4 gap-6 md:grid-cols-3">
        {[
          ["Only the client’s own words can be confirmed", "Code, not the AI, checks that every quote really exists. It also catches “don’t need”, “maybe” and “later”, in English and Hinglish."],
          ["Instant, and it still works when the AI doesn’t", "The first brief appears in milliseconds from plain code; the AI refines it a moment later. If the AI is slow or out of quota, nothing breaks."],
          ["Scope, price and proof in one place", "Packages that fit the client’s budget, each line tied to their words. The client chooses and signs, and every agent action is hash-chained so it can be replayed offline."],
        ].map(([h, p], n) => (
          <div key={h}>
            <span className="feature-num mb-2" aria-hidden="true">{n + 1}</span>
            <h2 className="text-lg font-bold">{h}</h2>
            <p className="mt-1 text-ink-soft">{p}</p>
          </div>
        ))}
      </section>

      {past.length > 0 && (
        <section id="recent" className="scroll-mt-4">
          <h2 className="mb-2 text-lg font-bold">Your recent briefs</h2>
          <ul className="grid gap-2 sm:grid-cols-2">
            {past.map((r) => (
              <li key={r.token}>
                <button type="button" onClick={() => onOpen(r.token)} className="w-full rounded-xl border border-line bg-surface p-3 text-left hover:bg-brand-soft">
                  <span className="block font-semibold">{r.title}</span>
                  <span className="text-sm text-ink-soft">{when(r.at)}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section id="fool-it" className="scroll-mt-4">
        <h2 className="text-2xl font-extrabold tracking-tight">Try to fool it</h2>
        <p className="mb-4 max-w-2xl text-ink-soft">The risk with AI briefs is invented requirements. Here is the guard, in the open. Attack it.</p>
        <FoolIt />
      </section>
    </div>
  );
}
