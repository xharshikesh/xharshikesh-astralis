import { Card, Chip, CopyButton, when } from "./ui.jsx";

const short = (fp) => `${fp.slice(0, 10)}…${fp.slice(-6)}`;

export function ChangeRequest({ changes }) {
  if (!changes) return null;
  if (!changes.is_change_request) {
    return (
      <Card className="border-green-mark bg-green-soft">
        <h3 className="text-lg font-bold text-green-ink">Nothing new in scope since sign-off</h3>
        <p className="text-sm">
          {changes.clarifications.length > 0
            ? `${changes.clarifications.length} answer(s) filled in details that were still open. That is normal, not extra work.`
            : "The latest messages did not add anything to the agreed scope."}
        </p>
      </Card>
    );
  }
  return (
    <Card className="border-amber-mark bg-amber-soft">
      <h3 className="text-lg font-bold text-amber-ink">Change request: this was not in the signed brief</h3>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
        {changes.additions.map((a) => (
          <li key={a.id}>
            <b>{a.text}</b> <span className="quote">“{a.quote}”</span>
          </li>
        ))}
        {changes.changes.map((c) => (
          <li key={c.label}>
            <b>{c.label} changed:</b> {c.from} → {c.to}
          </li>
        ))}
      </ul>
      <p className="mt-3 text-sm">A polite message you can send, so the extra work is agreed before it starts:</p>
      <pre className="mt-2 whitespace-pre-wrap rounded-xl bg-surface p-3 font-sans text-sm">{changes.message_en}</pre>
      <div className="mt-2 flex flex-wrap gap-2">
        <CopyButton variant="primary" label="Copy message" text={changes.message_en} />
        <CopyButton label="Copy in Hinglish" text={changes.message_hi} />
      </div>
    </Card>
  );
}

function List({ title, items, render, tone = "slate" }) {
  if (!items?.length) return null;
  return (
    <div>
      <h4 className="mb-1 flex items-center gap-2 text-sm font-semibold">
        {title} <Chip tone={tone}>{items.length}</Chip>
      </h4>
      <ul className="list-disc space-y-0.5 pl-5 text-sm">{items.map(render)}</ul>
    </div>
  );
}

export default function History({ data }) {
  const { diff, versions, signoffs, events, scope_changes } = data;
  const nothing = diff && !diff.added.length && !diff.answered.length && !diff.reopened.length && !diff.conflicts.length && !diff.dropped.length;
  return (
    <div className="space-y-4">
      <ChangeRequest changes={scope_changes} />

      {diff && (
        <Card>
          <h3 className="text-lg font-bold">What changed since the last version</h3>
          <p className="mb-3 text-sm text-ink-soft">
            Readiness {diff.score.before}% → {diff.score.after}%
          </p>
          <div className="space-y-3">
            <List title="New in the brief" tone="green" items={diff.added} render={(i) => <li key={i.id}>{i.text}</li>} />
            <List title="Questions now answered" tone="green" items={diff.answered} render={(m) => <li key={m.id}>{m.label}</li>} />
            <List title="Questions that opened up" tone="rose" items={diff.reopened} render={(m) => <li key={m.id}>{m.label}</li>} />
            <List title="Changes of mind" tone="amber" items={diff.conflicts} render={(c) => <li key={c.summary}>{c.summary}</li>} />
            <List title="No longer found" tone="slate" items={diff.dropped} render={(i) => <li key={i.id}>{i.text}</li>} />
            {nothing && <p className="text-sm text-ink-soft">Nothing changed in the brief.</p>}
          </div>
        </Card>
      )}

      <Card>
        <h3 className="text-lg font-bold">Versions</h3>
        <ol className="mt-2 space-y-2">
          {[...versions].reverse().map((v) => (
            <li key={v.n} className="flex flex-wrap items-center gap-2 text-sm">
              <b>Version {v.n}</b>
              <span className="text-ink-soft">{when(v.at)}</span>
              <Chip>{v.messages} message{v.messages > 1 ? "s" : ""}</Chip>
              <Chip tone={v.score >= 80 ? "green" : v.score >= 50 ? "amber" : "rose"}>{v.score}% settled</Chip>
              {v.sealed && <Chip tone="green">Signed</Chip>}
            </li>
          ))}
        </ol>
      </Card>

      {signoffs.length > 0 && (
        <Card>
          <h3 className="text-lg font-bold">Agreements</h3>
          <p className="mb-2 text-sm text-ink-soft">Each one is chained to the one before it, so history cannot be quietly rewritten.</p>
          <ol className="space-y-2 text-sm">
            {signoffs.map((s) => (
              <li key={s.fingerprint}>
                <b>{s.name}</b> approved version {s.version} on {when(s.at)}
                <br />
                <a className="font-mono text-xs text-brand-deep underline" href={`/?v=${s.fingerprint}`} target="_blank" rel="noopener noreferrer">
                  {short(s.fingerprint)}
                </a>
              </li>
            ))}
          </ol>
        </Card>
      )}

      <Card>
        <h3 className="text-lg font-bold">Activity</h3>
        <ul className="mt-2 space-y-1 text-sm">
          {[...events].reverse().map((e, i) => (
            <li key={i}>
              <span className="text-ink-soft">{when(e.at)}</span> · {e.detail}
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
