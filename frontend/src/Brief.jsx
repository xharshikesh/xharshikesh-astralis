import { Button, Chip, IMPACT_LABEL, TONE, cx, level } from "./ui.jsx";

const BAND = {
  not_ready: { bar: "bg-rose-ink", text: "text-rose-ink", box: "border-rose-mark bg-rose-soft" },
  rough: { bar: "bg-amber-ink", text: "text-amber-ink", box: "border-amber-mark bg-amber-soft" },
  ready: { bar: "bg-green-ink", text: "text-green-ink", box: "border-green-mark bg-green-soft" },
};

export function Readiness({ readiness }) {
  const b = BAND[readiness.band];
  return (
    <div className={cx("rounded-2xl border p-4", b.box)}>
      <div className="flex items-baseline justify-between gap-3">
        <p className={cx("text-xl font-bold", b.text)}>{readiness.label}</p>
        <p className="text-sm font-medium text-ink-soft">{readiness.score}% of the details are settled</p>
      </div>
      <div
        className="mt-2 h-2 overflow-hidden rounded-full bg-surface/80"
        role="meter"
        aria-label="How ready this brief is to quote"
        aria-valuenow={readiness.score}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div className={cx("h-full rounded-full transition-[width] duration-500", b.bar)} style={{ width: `${readiness.score}%` }} />
      </div>
      {readiness.reasons.length > 0 && (
        <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-ink">
          {readiness.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

function SourceBadge({ source = [] }) {
  if (source.includes("ai") && source.includes("rules"))
    return <Chip tone="green" title="The AI and the rule engine both found this, independently">2 checks agree</Chip>;
  if (source.includes("ai")) return <Chip tone="brand" title="Found by the AI, then proved by code">AI + code proof</Chip>;
  if (source.some((s) => s.startsWith("answer:client"))) return <Chip tone="brand">Typed by the client</Chip>;
  if (source.some((s) => s.startsWith("answer:"))) return <Chip tone="brand">Typed by you</Chip>;
  return <Chip tone="slate" title="Found by the rule engine, which uses no AI">Rule engine</Chip>;
}

function Lane({ tone, title, hint, count, children }) {
  return (
    <section className={cx("rounded-2xl border border-line border-l-4 bg-surface p-4", TONE[tone].bar)}>
      <h3 className="text-lg font-bold">
        {title} <span className="font-medium text-ink-soft">({count})</span>
      </h3>
      <p className="mb-3 text-sm text-ink-soft">{hint}</p>
      <ul className="space-y-2">{children}</ul>
    </section>
  );
}

function Row({ id, active, onSelect, children, actions }) {
  return (
    <li className={cx("rounded-xl border bg-paper/60 transition-colors", active === id ? "border-ink bg-surface" : "border-transparent")}>
      <button type="button" className="block w-full px-3 py-2.5 text-left" onClick={() => onSelect(id)} aria-pressed={active === id}>
        {children}
      </button>
      {actions && <div className="px-3 pb-2.5">{actions}</div>}
    </li>
  );
}

const Quote = ({ tone, children }) => (
  <q className={cx("quote mt-1.5 block rounded-md px-2 py-1 text-[15px]", TONE[tone].quote)}>{children}</q>
);

export default function BriefView({ brief, active, onSelect, canReset, onDecision }) {
  return (
    <div className="space-y-4">
      {brief.conflicts.length > 0 && (
        <section className="rounded-2xl border border-amber-mark bg-amber-soft p-4">
          <h3 className="text-lg font-bold text-amber-ink">The client changed their mind</h3>
          <ul className="mt-2 space-y-2">
            {brief.conflicts.map((c, n) => (
              <li key={n} className="text-sm">
                <button type="button" className="text-left underline-offset-2 hover:underline" onClick={() => onSelect(`k${n}n`)}>
                  {c.summary}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <Lane tone="green" title="Confirmed" hint="The client said this. The words are proved by code." count={brief.confirmed.length}>
        {brief.confirmed.map((i) => (
          <Row key={i.id} id={i.id} active={active} onSelect={onSelect}>
            <span className="font-semibold">{i.text}</span>
            <Quote tone="green">{i.quote}</Quote>
            <span className="mt-1.5 flex flex-wrap gap-1.5">
              <SourceBadge source={i.source} />
              {i.evidence && <Chip>Message {i.evidence.message + 1}</Chip>}
            </span>
          </Row>
        ))}
        {brief.confirmed.length === 0 && <li className="text-sm text-ink-soft">Nothing is confirmed yet. Ask the client the questions below.</li>}
      </Lane>

      {brief.excluded.length > 0 && (
        <Lane tone="slate" title="Not included" hint="The client said no to these. Do not build them." count={brief.excluded.length}>
          {brief.excluded.map((i) => (
            <Row key={i.id} id={i.id} active={active} onSelect={onSelect}>
              <span className="font-semibold">{i.text}</span>
              <Quote tone="slate">{i.quote}</Quote>
              <span className="mt-1.5 flex flex-wrap gap-1.5"><SourceBadge source={i.source} /></span>
            </Row>
          ))}
        </Lane>
      )}

      <Lane tone="amber" title="Assumed" hint="Guesses and unsure remarks. Only approved ones become scope." count={brief.assumed.length}>
        {brief.assumed.map((a) => {
          const d = a.decision;
          return (
            <Row
              key={a.id}
              id={a.id}
              active={active}
              onSelect={onSelect}
              actions={
                canReset && d?.state === "rejected" ? (
                  <Button variant="quiet" onClick={() => onDecision(a.id, "undecided")}>Reset after talking to the client</Button>
                ) : null
              }
            >
              <span className="font-semibold">{a.text}</span>
              {a.quote && <Quote tone="amber">{a.quote}</Quote>}
              <span className="mt-1 block text-sm text-amber-ink">{a.reason}</span>
              {d?.state === "approved" && <span className="mt-1.5 block"><Chip tone="green">Approved by the {d.by}</Chip></span>}
              {d?.state === "rejected" && (
                <span className="mt-1.5 block text-sm text-rose-ink">
                  <Chip tone="rose">Marked “not right” by the {d.by}</Chip>
                  {d.comment && <span className="quote ml-2">“{d.comment}”</span>}
                </span>
              )}
            </Row>
          );
        })}
        {brief.assumed.length === 0 && <li className="text-sm text-ink-soft">No assumptions.</li>}
      </Lane>

      <Lane tone="rose" title="Missing" hint="Most important first. Ranked by effect on cost, timeline and scope." count={brief.missing.length}>
        {brief.missing.map((m) => {
          const [name, tone] = level(m.priority);
          return (
            <Row key={m.id} id={`m_${m.id}`} active={active} onSelect={onSelect}>
              <span className="flex flex-wrap items-center gap-1.5">
                <span className="font-semibold">{m.label}</span>
                <Chip tone={tone}>{name}</Chip>
                {m.status === "partial" && <Chip tone="amber">Partly answered</Chip>}
              </span>
              {m.note && <span className="mt-0.5 block text-sm text-amber-ink">{m.note}</span>}
              <span className="mt-1 block text-sm">{m.question}</span>
              <span className="mt-1.5 flex flex-wrap items-center gap-1.5">
                {m.impacts.map((i) => (
                  <Chip key={i} title="What this detail changes">{IMPACT_LABEL[i]}</Chip>
                ))}
              </span>
              <span className="mt-1 block text-sm text-ink-soft">{m.why}</span>
            </Row>
          );
        })}
        {brief.missing.length === 0 && <li className="font-medium text-green-ink">Every checklist question has an answer.</li>}
      </Lane>

      <section className="rounded-2xl border border-line bg-surface p-4">
        <h3 className="text-lg font-bold">Definition of done</h3>
        <p className="mb-3 text-sm text-ink-soft">Each line comes from the client&rsquo;s words or a standard handover check.</p>
        <ul className="space-y-1.5 text-sm">
          {brief.done.map((d, i) => (
            <li key={i} className="flex items-start gap-2">
              <span aria-hidden className="mt-1 h-3.5 w-3.5 shrink-0 rounded-sm border border-ink-soft" />
              <span>{d.text}</span>
              {d.from === "standard" && <Chip>Standard check</Chip>}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
