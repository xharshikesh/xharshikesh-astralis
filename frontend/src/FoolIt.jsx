import { useEffect, useState } from "react";
import { proof, selftest } from "./api.js";
import Transcript from "./Transcript.jsx";
import { Alert, Button, Card, Chip, cx } from "./ui.jsx";

const field = "w-full rounded-lg border border-line bg-surface p-2.5 text-sm";
const VERDICT = {
  confirmed: ["green", "Confirmed", "The words exist and nothing contradicts them."],
  excluded: ["slate", "Recorded as “not included”", "The client said no, and the AI agrees."],
  assumed: ["amber", "Demoted to Assumed", ""],
  rejected: ["rose", "Blocked", ""],
};
const MARK_TONE = { confirmed: "green", excluded: "slate", assumed: "amber", rejected: "rose" };

export default function FoolIt({ defaultMessage = "We don't need online payments. Maybe a blog later." }) {
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState(defaultMessage);
  const [claim, setClaim] = useState("Client wants online payments");
  const [quote, setQuote] = useState("online payments");
  const [polarity, setPolarity] = useState("include");
  const [verdict, setVerdict] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    selftest()
      .then((r) => (Array.isArray(r?.cases) ? setReport(r) : setError("The attack report did not load. Reload to try again.")))
      .catch((e) => setError(e.message));
  }, []);

  async function judge() {
    setBusy(true);
    setError("");
    try {
      setVerdict(await proof({ message, claim, quote, polarity }));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const v = verdict && VERDICT[verdict.verdict];
  return (
    <div className="space-y-4">
      <Card>
        <h3 className="text-lg font-bold">Make up an AI answer and try to sneak it in</h3>
        <p className="mb-3 text-sm text-ink-soft">
          Pretend you are a careless AI. Type what the client wrote, then a claim and the quote you say proves it. The code judges it, with no AI involved.
        </p>
        <label className="text-sm font-medium" htmlFor="fool_msg">What the client wrote</label>
        <textarea id="fool_msg" className={cx(field, "mt-1 font-serif")} rows={3} maxLength={4000} value={message} onChange={(e) => setMessage(e.target.value)} />
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          <div>
            <label className="text-sm font-medium" htmlFor="fool_claim">The AI’s claim</label>
            <input id="fool_claim" className={cx(field, "mt-1")} maxLength={300} value={claim} onChange={(e) => setClaim(e.target.value)} />
          </div>
          <div>
            <label className="text-sm font-medium" htmlFor="fool_quote">The quote it says proves it</label>
            <input id="fool_quote" className={cx(field, "mt-1 font-serif")} maxLength={500} value={quote} onChange={(e) => setQuote(e.target.value)} />
          </div>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <label className="text-sm font-medium" htmlFor="fool_pol">The AI says the client</label>
          <select id="fool_pol" className="rounded-lg border border-line bg-surface p-2 text-sm" value={polarity} onChange={(e) => setPolarity(e.target.value)}>
            <option value="include">wants it</option>
            <option value="exclude">does NOT want it</option>
          </select>
          <Button disabled={busy || !message.trim() || !quote.trim()} onClick={judge}>Judge this claim</Button>
        </div>
        {error && <div className="mt-3"><Alert>{error}</Alert></div>}
        {verdict && (
          <div className="mt-4 space-y-3" aria-live="polite">
            <div className="flex flex-wrap items-center gap-2">
              <Chip tone={v[0]}>{v[1]}</Chip>
              <span className="text-sm">{verdict.reason || v[2]}</span>
            </div>
            {verdict.evidence && (
              <Transcript
                messages={[message]}
                marks={[{ id: "proof", message: 0, start: verdict.evidence.start, end: verdict.evidence.end, tone: MARK_TONE[verdict.verdict] }]}
                active="proof"
              />
            )}
          </div>
        )}
      </Card>

      <Card>
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h3 className="text-lg font-bold">Eleven ready-made attacks</h3>
          {report && (
            <Chip tone={report.passed === report.total ? "green" : "rose"}>
              {report.passed} of {report.total} blocked
            </Chip>
          )}
        </div>
        <p className="mb-3 text-sm text-ink-soft">Run live on this server every time you open this page. Nothing here is saved or pre-written.</p>
        {!report && !error && <p className="text-sm text-ink-soft" role="status">Running the attacks…</p>}
        <ul className="space-y-2">
          {report?.cases.map((c) => (
            <li key={c.name}>
              <details className="rounded-xl border border-line bg-paper/60 px-3 py-2">
                <summary className="flex cursor-pointer items-center justify-between gap-2 text-sm font-semibold">
                  <span>{c.name}</span>
                  <Chip tone={c.passed ? "green" : "rose"}>{c.passed ? "Blocked" : "Got through"}</Chip>
                </summary>
                <p className="mt-2 text-sm">{c.attack}</p>
                <p className="mt-1 text-sm text-ink-soft">{c.why}</p>
              </details>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
