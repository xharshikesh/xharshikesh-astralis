import FoolIt from "./FoolIt.jsx";
import { Card, Chip } from "./ui.jsx";

const MODE = {
  "ai+rules": "The AI read the messages. Code then proved every quote, and the rule engine (no AI) checked independently.",
  rules: "The AI was off or unavailable, so the rule engine did all the reading. The proof rules are identical; it just finds fewer details.",
  recorded: "This is a recording of an earlier AI run, replayed instantly (stage mode, or the live AI was unavailable). The proof rules ran on it as usual.",
  saved: "The live AI was unavailable, so this is a saved AI result for the bakery example. The proof rules ran on it as usual.",
};

function Stat({ n, label, tone }) {
  return (
    <div className="rounded-xl border border-line bg-paper/60 p-3">
      <p className="text-2xl font-bold">{n}</p>
      <p className="text-sm text-ink-soft">{label}</p>
    </div>
  );
}

export default function Proof({ brief }) {
  const a = brief.audit;
  return (
    <div className="space-y-4">
      <Card>
        <h3 className="text-lg font-bold">Trust report for this brief</h3>
        <p className="mb-3 text-sm text-ink-soft">{MODE[a.mode]}</p>
        {a.ai_note && <p className="mb-3 text-sm text-amber-ink">{a.ai_note}</p>}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat n={a.proposed} label="claims the AI proposed" />
          <Stat n={a.verified} label="proved by code" />
          <Stat n={a.blocked.length} label="blocked or demoted" />
          <Stat n={a.agreed} label="found by AI and rules" />
        </div>
        {a.injection && (
          <p className="mt-3 rounded-lg border border-amber-mark bg-amber-soft p-3 text-sm text-amber-ink">
            A message looks like it is giving instructions to an AI. Scopeline ignores them: only words the client actually wrote can become requirements.
          </p>
        )}
        {a.blocked.length > 0 && (
          <div className="mt-4">
            <h4 className="mb-1 text-sm font-semibold">What the code stopped</h4>
            <ul className="space-y-2 text-sm">
              {a.blocked.map((b, i) => (
                <li key={i} className="rounded-xl border border-line bg-paper/60 p-2.5">
                  <Chip tone="amber">{b.kind}</Chip> <b>{b.text}</b>
                  {b.claimed_quote && <span className="quote block text-ink-soft">AI said the client wrote: “{b.claimed_quote}”</span>}
                  <span className="block text-ink-soft">{b.reason}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
        <p className="mt-4 text-xs text-ink-soft">
          Honest limit: code proves the client&rsquo;s words exist and are not negated or hedged. It cannot prove the AI understood them. That is why every quote is shown next to the claim.
        </p>
      </Card>
      <FoolIt defaultMessage={brief.messages[0]} />
    </div>
  );
}
