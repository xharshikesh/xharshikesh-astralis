import { useState } from "react";
import { pdfUrl } from "./api.js";
import { Alert, Button, Card, Chip, LinkButton, Logo, cx, when } from "./ui.jsx";

const field = "w-full rounded-lg border border-line bg-surface p-3 text-base";

const inr = (n) => "₹" + Math.round(n).toLocaleString("en-IN");
const FIT = { fits: "Fits your budget", tight: "Close to your budget", over: "Above your budget" };

function Packages({ estimate, chosen, locked, busy, onChoose }) {
  return (
    <Card>
      <h2 className="text-xl font-bold">Choose a package</h2>
      <p className="mb-3 text-sm text-ink-soft">Each one shows what is inside, in your own words. Pick the one you want. {estimate.disclaimer}</p>
      <ul className="grid gap-3">
        {estimate.packages.map((p) => {
          const picked = chosen?.id === p.id;
          return (
            <li key={p.id} className={cx("rounded-xl border p-3", picked ? "border-green-ink bg-green-soft" : "border-line bg-surface")}>
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h3 className="text-lg font-bold">{p.label}</h3>
                <p className="text-xl font-extrabold">{inr(p.cost[1])}</p>
              </div>
              <p className="text-sm text-ink-soft">Between {inr(p.cost[0])} and {inr(p.cost[2])} · about {p.days} working day{p.days > 1 ? "s" : ""}{FIT[p.fit] ? ` · ${FIT[p.fit]}` : ""}</p>
              <ul className="mt-2 space-y-1 text-sm">
                {p.items.map((i) => <li key={i.name}>{i.name}{i.quote && <q className="quote ml-1 text-ink-soft">{i.quote}</q>}</li>)}
              </ul>
              <Button className="mt-3" variant={picked ? "quiet" : "primary"} disabled={busy || locked || picked} aria-pressed={picked} onClick={() => onChoose(p.id)}>
                {picked ? "Chosen" : `Choose ${p.label}`}
              </Button>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}

export default function Client({ data, token, busy, error, onSave, onSign, onChoose }) {
  const brief = data.brief;
  const [answers, setAnswers] = useState({});
  const [decisions, setDecisions] = useState(() => Object.fromEntries(brief.assumed.filter((a) => a.decision).map((a) => [a.id, a.decision.state])));
  const [comments, setComments] = useState(() => Object.fromEntries(brief.assumed.filter((a) => a.decision?.comment).map((a) => [a.id, a.decision.comment])));
  const [lang, setLang] = useState(brief.hinglish ? "hi" : "en");
  const [name, setName] = useState("");
  const [agree, setAgree] = useState(false);
  const [saved, setSaved] = useState(false);

  const typed = Object.fromEntries(Object.entries(answers).filter(([, v]) => v.trim()));
  const changedDecisions = Object.fromEntries(
    Object.entries(decisions).filter(([id, s]) => (brief.assumed.find((a) => a.id === id)?.decision?.state || "undecided") !== s),
  );
  const anyRejected = Object.values(decisions).includes("rejected");
  const hasWork = Object.keys(typed).length > 0 || Object.keys(changedDecisions).length > 0;

  async function save() {
    const ok = await onSave(typed, changedDecisions, comments);
    if (ok) {
      setAnswers({});
      setSaved(true);
    }
    return ok;
  }

  async function sign() {
    if (hasWork && !(await save())) return;
    await onSign(name);
  }

  const signed = data.signed_current;
  const changes = data.scope_changes;
  return (
    <main className="mx-auto max-w-2xl space-y-5 p-4 pb-16 md:py-10">
      <header>
        <Logo className="text-brand-deep" />
        <h1 className="text-3xl font-extrabold tracking-tight">Your project brief</h1>
        <p className="mt-2 text-ink-soft">
          This is what we understood from your messages. Please check it. It takes a few minutes, and your answers go straight to the person building it.
        </p>
      </header>

      {error && <Alert>{error}</Alert>}
      {saved && !error && <Alert tone="green">Saved. Thank you.</Alert>}

      {signed && (
        <Card className="border-green-mark bg-green-soft">
          <h2 className="text-xl font-bold text-green-ink">You approved this brief</h2>
          <p className="mt-1 text-sm">
            {data.signoff.name} · {when(data.signoff.at)}. Anything not listed as agreed below is not part of the project until you both agree to add it.
          </p>
          {data.signoff.package && <p className="mt-1 text-sm">Package: <b>{data.signoff.package}</b></p>}
          <p className="mt-2 break-all font-mono text-xs">Fingerprint: {data.signoff.fingerprint}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <LinkButton href={pdfUrl(token)}>Download the signed PDF</LinkButton>
            <LinkButton href={`/?v=${data.signoff.fingerprint}`} target="_blank" rel="noopener noreferrer">Check the fingerprint</LinkButton>
          </div>
        </Card>
      )}

      {!signed && changes?.is_change_request && (
        <Card className="border-amber-mark bg-amber-soft">
          <h2 className="text-lg font-bold text-amber-ink">New since you approved</h2>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
            {changes.additions.map((a) => <li key={a.id}>{a.text}</li>)}
            {changes.changes.map((c) => <li key={c.label}>{c.label}: {c.from} → {c.to}</li>)}
          </ul>
          <p className="mt-2 text-sm">These need your approval and may change the time or cost.</p>
        </Card>
      )}

      <Card>
        <h2 className="text-xl font-bold">What we understood</h2>
        <ul className="mt-3 space-y-3">
          {brief.confirmed.map((i) => (
            <li key={i.id}>
              <p className="font-semibold">{i.text}</p>
              <q className="quote mt-1 block rounded-md bg-green-soft px-2 py-1 text-green-ink">{i.quote}</q>
            </li>
          ))}
          {brief.confirmed.length === 0 && <li className="text-ink-soft">Nothing yet. Please answer the questions below.</li>}
        </ul>
        {brief.excluded.length > 0 && (
          <>
            <h3 className="mt-5 font-bold">We will not build</h3>
            <ul className="mt-2 space-y-2">
              {brief.excluded.map((i) => (
                <li key={i.id}>
                  {i.text} <q className="quote text-slate-ink">{i.quote}</q>
                </li>
              ))}
            </ul>
          </>
        )}
      </Card>

      {data.estimate && <Packages estimate={data.estimate} chosen={data.package_choice} locked={signed} busy={busy} onChoose={onChoose} />}

      {brief.assumed.length > 0 && (
        <Card>
          <h2 className="text-xl font-bold">Please check our guesses</h2>
          <p className="mb-3 text-sm text-ink-soft">You did not say these, but they are usual for this kind of project. Tell us if any is wrong.</p>
          <ul className="space-y-4">
            {brief.assumed.map((a) => {
              const state = decisions[a.id];
              return (
                <li key={a.id}>
                  <p className="font-medium">{a.text}</p>
                  {a.quote && <q className="quote block text-sm text-amber-ink">{a.quote}</q>}
                  <div className="mt-2 flex flex-wrap gap-2" role="group" aria-label={`Is this right? ${a.text}`}>
                    <button
                      type="button"
                      aria-pressed={state === "approved"}
                      onClick={() => setDecisions({ ...decisions, [a.id]: "approved" })}
                      className={cx("rounded-lg border px-4 py-2 text-sm font-semibold", state === "approved" ? "border-green-ink bg-green-soft text-green-ink" : "border-line bg-surface")}
                    >
                      Yes, that is right
                    </button>
                    <button
                      type="button"
                      aria-pressed={state === "rejected"}
                      onClick={() => setDecisions({ ...decisions, [a.id]: "rejected" })}
                      className={cx("rounded-lg border px-4 py-2 text-sm font-semibold", state === "rejected" ? "border-rose-ink bg-rose-soft text-rose-ink" : "border-line bg-surface")}
                    >
                      Not right
                    </button>
                  </div>
                  {state === "rejected" && (
                    <input
                      className={cx(field, "mt-2")}
                      aria-label="What should it be instead?"
                      placeholder="What should it be instead?"
                      maxLength={300}
                      value={comments[a.id] || ""}
                      onChange={(e) => setComments({ ...comments, [a.id]: e.target.value })}
                    />
                  )}
                </li>
              );
            })}
          </ul>
        </Card>
      )}

      {brief.missing.length > 0 && (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-xl font-bold">A few questions</h2>
            <div role="group" aria-label="Language" className="inline-flex rounded-lg border border-line bg-paper p-0.5 text-sm">
              {[["en", "English"], ["hi", "Hinglish"]].map(([v, n]) => (
                <button key={v} type="button" aria-pressed={lang === v} onClick={() => setLang(v)} className={cx("rounded-md px-3 py-1.5 font-semibold", lang === v ? "bg-surface text-brand-deep shadow-sm" : "text-ink-soft")}>{n}</button>
              ))}
            </div>
          </div>
          <p className="mb-3 text-sm text-ink-soft">Answer what you can. Short answers are fine, and “not needed” is a valid answer.</p>
          <ul className="space-y-4">
            {brief.missing.map((m) => (
              <li key={m.id}>
                <label htmlFor={`q_${m.id}`} className="font-medium">{lang === "hi" ? m.question_hi : m.question}</label>
                <p className="text-xs text-ink-soft">Why we ask: {m.why}</p>
                <textarea id={`q_${m.id}`} rows={2} maxLength={500} className={cx(field, "mt-1")} value={answers[m.id] || ""} onChange={(e) => setAnswers({ ...answers, [m.id]: e.target.value })} />
              </li>
            ))}
          </ul>
        </Card>
      )}

      {!signed && (
        <div className="flex flex-wrap gap-2">
          <Button variant="quiet" disabled={busy || !hasWork} onClick={save}>Save my answers</Button>
        </div>
      )}

      {!signed && (
        <Card className="border-brand/40">
          <h2 className="text-xl font-bold">Approve this brief</h2>
          <p className="mt-1 text-sm text-ink-soft">
            Approving means the items under “What we understood”, and the guesses you marked right, are the agreed project. Questions still open and guesses you did not approve are not agreed yet.
          </p>
          {data.estimate && !data.package_choice && <div className="mt-3"><Alert tone="amber">Please choose a package above first.</Alert></div>}
          {anyRejected && <div className="mt-3"><Alert tone="amber">You marked a guess as not right. Save your answers and ask the developer to update the brief before approving.</Alert></div>}
          <label htmlFor="signer" className="mt-4 block text-sm font-medium">Your full name</label>
          <input id="signer" className={cx(field, "mt-1")} autoComplete="name" maxLength={80} value={name} onChange={(e) => setName(e.target.value)} />
          <label className="mt-3 flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-1 h-4 w-4" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
            I agree that this brief describes what I want.
          </label>
          <Button className="mt-4" disabled={busy || anyRejected || !agree || name.trim().length < 2 || brief.confirmed.length === 0 || (data.estimate && !data.package_choice)} onClick={sign}>
            Approve this brief
          </Button>
        </Card>
      )}
    </main>
  );
}
