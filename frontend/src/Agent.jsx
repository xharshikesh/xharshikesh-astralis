import { useState } from "react";
import { getProofPack, proofUrl } from "./api.js";
import { Alert, Button, Card, Chip, CopyButton, LinkButton, cx, when } from "./ui.jsx";

const STATUS = {
  done: ["green", "Done by the agent"],
  you: ["rose", "Needs you"],
  client: ["amber", "Waiting for the client"],
  watching: ["brand", "Watching"],
};
const TOOL = {
  ingest: "Read the messages", ai_extract: "Ask the AI to read", verify_claims: "Prove every claim", rule_engine: "Rule engine reads",
  resolve_entities: "Check budget and dates", coverage: "Match the checklist", readiness: "Score readiness", draft_questions: "Draft the questions",
  estimate: "Price the scope", answers_saved: "Answers saved", assumptions_decided: "Guesses decided", estimate_settings: "Estimate settings",
  package_chosen: "Package chosen", signed: "Brief sealed",
};

// The same canonical JSON the server hashes: keys sorted, no spaces, whole numbers only.
export const canon = (v) =>
  Array.isArray(v) ? `[${v.map(canon).join(",")}]`
  : v && typeof v === "object" ? `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}:${canon(v[k])}`).join(",")}}`
  : JSON.stringify(v);

export async function sha256(text) {
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export async function verifyChain(events) {
  let previous = "";
  for (let i = 0; i < events.length; i++) {
    const { prev, hash, ...core } = events[i];
    if (prev !== previous || (await sha256(`${previous}\n${canon(core)}`)) !== hash) return { ok: false, brokenAt: i + 1 };
    previous = hash;
  }
  return { ok: true, count: events.length, head: previous };
}

const short = (summary) =>
  Object.entries(summary || {}).map(([k, v]) => `${k}: ${typeof v === "object" && v !== null ? JSON.stringify(v) : v}`).join(" · ");

export default function Agent({ data, onGo }) {
  const a = data.agent;
  const t = data.timing || {};
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const token = data.tokens.edit;

  async function check() {
    setBusy(true);
    setError("");
    try {
      const pack = await getProofPack(token);
      setResult(await verifyChain(pack.trace));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const next = a.agenda.find((s) => s.status === "you" || s.status === "client");
  return (
    <div className="space-y-4">
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-lg font-bold">Scope Agent: mission control</h3>
          <Chip tone={a.trace_ok ? "green" : "rose"}>{a.trace_ok ? "Flight recorder intact" : "Flight recorder BROKEN"}</Chip>
        </div>
        <p className="mb-3 text-sm text-ink-soft">
          The AI only reads. Every decision after that is plain, testable code. The agent runs the safe steps itself, queues the ones that need a person, and says who owns each.
        </p>
        <ol className="space-y-2">
          {a.agenda.map((s) => {
            const [tone, label] = STATUS[s.status];
            return (
              <li key={s.id} className={cx("rounded-xl border px-3 py-2", s === next ? "border-ink bg-surface" : "border-line bg-paper/60")}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold">{s.title}</span>
                  <span className="flex items-center gap-2">
                    <Chip tone={tone}>{label}</Chip>
                    {s.tab && s.status !== "done" && <Button variant="ghost" onClick={() => onGo(s.tab)}>Open</Button>}
                  </span>
                </div>
                {s.detail && <p className="text-sm text-ink-soft">{s.detail}</p>}
              </li>
            );
          })}
        </ol>
      </Card>

      <Card>
        <h3 className="mb-2 text-lg font-bold">Telemetry</h3>
        <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
          {[
            ["First brief on screen", t.first_paint_ms != null ? `${t.first_paint_ms} ms` : "n/a"],
            ["AI reading", t.ai_source && t.ai_source !== "none" ? `${t.ai_source} · ${t.ai_ms} ms` : "not used"],
            ["Brief built in", `${t.build_ms ?? 0} ms`],
            ["Engine", data.engine],
          ].map(([k, v]) => (
            <div key={k} className="rounded-xl border border-line bg-paper/60 p-2.5">
              <dt className="text-xs text-ink-soft">{k}</dt>
              <dd className="font-semibold">{v}</dd>
            </div>
          ))}
        </dl>
      </Card>

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-lg font-bold">Flight recorder</h3>
          <span className="text-sm text-ink-soft">{a.trace_total} events, each chained to the one before</span>
        </div>
        <ol className="mt-2 space-y-1.5" aria-label="Agent events, newest last">
          {a.trace.map((e, i) => (
            <li key={e.hash} className="rise rounded-lg border border-line bg-paper/60 px-3 py-1.5 text-sm" style={{ animationDelay: `${Math.min(i, 14) * 35}ms` }}>
              <div className="flex flex-wrap items-center gap-2">
                <b>{TOOL[e.tool] || e.tool}</b>
                <Chip tone={e.by === "agent" ? "brand" : "amber"}>{e.by}</Chip>
                {e.ms > 0 && <span className="text-xs text-ink-soft">{e.ms} ms</span>}
                <span className="ml-auto font-mono text-xs text-ink-soft" title={e.hash}>{e.hash.slice(0, 8)}</span>
              </div>
              <p className="break-words text-xs text-ink-soft">{short(e.summary)}</p>
            </li>
          ))}
        </ol>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <Button disabled={busy} onClick={check}>{busy ? "Recomputing…" : "Check the whole recorder in my browser"}</Button>
          <LinkButton href={proofUrl(token)}>Download the proof pack</LinkButton>
        </div>
        {error && <div className="mt-2"><Alert>{error}</Alert></div>}
        {result && (
          <div className="mt-3" role="status">
            {result.ok
              ? <Alert tone="green">Your browser recomputed all {result.count} hashes from scratch. The chain is intact. Head: <span className="font-mono">{result.head.slice(0, 16)}…</span></Alert>
              : <Alert>The chain is broken at event {result.brokenAt}. Something was changed after it was written.</Alert>}
          </div>
        )}
        <div className="mt-4 rounded-xl bg-paper p-3 text-sm">
          <p className="font-semibold">Replay it offline, with no server and no AI</p>
          <p className="text-ink-soft">The AI&rsquo;s raw answer is frozen inside the pack, so the brief rebuilds exactly and the fingerprints are re-checked.</p>
          <code className="mt-1 block break-all text-xs">python -m backend.tools.replay scopeline-proof-pack.json</code>
          <div className="mt-2"><CopyButton label="Copy command" text="python -m backend.tools.replay scopeline-proof-pack.json" /></div>
        </div>
      </Card>
    </div>
  );
}
