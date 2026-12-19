import { useEffect, useState } from "react";
import QRCode from "qrcode";
import { Button, Card, CopyButton, LinkButton, cx } from "./ui.jsx";

const field = "w-full rounded-lg border border-line bg-surface p-2.5 text-sm";

function QR({ value }) {
  const [svg, setSvg] = useState("");
  useEffect(() => {
    let live = true;
    QRCode.toString(value, { type: "svg", margin: 1, width: 160 }).then((out) => live && setSvg(out)).catch(() => {});
    return () => { live = false; };
  }, [value]);
  return <div role="img" aria-label="QR code for the client link" className="h-40 w-40 shrink-0 rounded-lg border border-line bg-surface p-1 [&>svg]:h-full [&>svg]:w-full" dangerouslySetInnerHTML={{ __html: svg }} />;
}

function Segment({ value, onChange, options, label }) {
  return (
    <div role="group" aria-label={label} className="inline-flex rounded-lg border border-line bg-paper p-0.5">
      {options.map(([v, name]) => (
        <button
          key={v}
          type="button"
          aria-pressed={value === v}
          onClick={() => onChange(v)}
          className={cx("rounded-md px-3 py-1.5 text-sm font-semibold", value === v ? "bg-surface text-brand-deep shadow-sm" : "text-ink-soft")}
        >
          {name}
        </button>
      ))}
    </div>
  );
}

export function messageFor({ lang, channel, questions, link }) {
  const intro = lang === "hi" ? "Hi! Kaam shuru karne se pehle, kya aap ye bata sakte hain?" : "Hi! Before I start, could you please answer these?";
  const outro = lang === "hi" ? "Aap yahan bhi jawab de sakte hain (1 minute lagega):" : "You can also answer here (takes a minute):";
  const list = questions.map((q, i) => `${i + 1}. ${q}`).join("\n");
  if (channel === "email") return `Subject: A few questions before we start\n\nHello,\n\n${intro}\n\n${list}\n\n${outro}\n${link}\n\nThanks!`;
  if (channel === "whatsapp") return `*${intro}*\n\n${list}\n\n${outro}\n${link}`;
  return `${intro}\n\n${list}`;
}

export default function Ask({ data, busy, onAnswers, onReply }) {
  const brief = data.brief;
  const [lang, setLang] = useState(brief.hinglish ? "hi" : "en");
  const [channel, setChannel] = useState("whatsapp");
  const [typed, setTyped] = useState({});
  const [reply, setReply] = useState("");
  const clientLink = `${window.location.origin}/?c=${data.tokens.client}`;
  const viewLink = `${window.location.origin}/?s=${data.tokens.view}`;
  const questions = brief.missing.map((m) => (lang === "hi" ? m.question_hi : m.question));
  const text = messageFor({ lang, channel, questions, link: clientLink });

  return (
    <div className="space-y-4">
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-lg font-bold">Send the questions</h3>
          <div className="flex flex-wrap gap-2">
            <Segment label="Language" value={lang} onChange={setLang} options={[["en", "English"], ["hi", "Hinglish"]]} />
            <Segment label="Where you will send it" value={channel} onChange={setChannel} options={[["whatsapp", "WhatsApp"], ["email", "Email"], ["plain", "Plain"]]} />
          </div>
        </div>
        {brief.missing.length === 0 ? (
          <p className="mt-3 rounded-lg bg-green-soft p-3 font-medium text-green-ink">All questions are answered. Send the client link to get the brief approved.</p>
        ) : (
          <>
            <pre className="scroll-quiet mt-3 max-h-72 overflow-auto whitespace-pre-wrap rounded-xl bg-paper p-3 font-sans text-sm" aria-label="Message preview">{text}</pre>
            <div className="mt-3 flex flex-wrap gap-2">
              <CopyButton variant="primary" label="Copy message" text={text} />
              <LinkButton href={`https://wa.me/?text=${encodeURIComponent(text)}`} target="_blank" rel="noopener noreferrer">
                Open in WhatsApp
              </LinkButton>
            </div>
            <p className="mt-2 text-xs text-ink-soft">The message includes the client&rsquo;s private link, so they can answer in a minute instead of typing back.</p>
          </>
        )}
      </Card>

      <Card>
        <h3 className="text-lg font-bold">Links for this project</h3>
        <dl className="mt-3 space-y-3 text-sm">
          <div className="flex flex-wrap items-start gap-4">
            <QR value={clientLink} />
            <div className="min-w-0 flex-1">
              <dt className="font-semibold">Client link</dt>
              <dd className="text-ink-soft">The client answers questions, chooses a package, approves assumptions and signs. Let them scan the code with their phone, or send the link. This page updates by itself as they go.</dd>
              <dd className="mt-1.5 flex flex-wrap gap-2">
                <CopyButton label="Copy client link" text={clientLink} />
                <LinkButton href={clientLink} target="_blank" rel="noopener noreferrer">Preview as the client</LinkButton>
              </dd>
            </div>
          </div>
          <div>
            <dt className="font-semibold">Read-only link</dt>
            <dd className="text-ink-soft">Anyone with it can read the brief. They cannot change anything.</dd>
            <dd className="mt-1.5"><CopyButton label="Copy read-only link" text={viewLink} /></dd>
          </div>
        </dl>
      </Card>

      {brief.missing.length > 0 && (
        <Card>
          <h3 className="text-lg font-bold">Type answers you got elsewhere</h3>
          <p className="mb-3 text-sm text-ink-soft">For example from a phone call. Each answer closes its question and is saved as written.</p>
          <ul className="space-y-3">
            {brief.missing.map((m) => (
              <li key={m.id}>
                <label className="text-sm font-medium" htmlFor={`ans_${m.id}`}>{m.label}</label>
                <input
                  id={`ans_${m.id}`}
                  className={cx(field, "mt-1")}
                  maxLength={500}
                  placeholder="Type the client's answer"
                  value={typed[m.id] || ""}
                  onChange={(e) => setTyped({ ...typed, [m.id]: e.target.value })}
                />
              </li>
            ))}
          </ul>
          <Button className="mt-3" disabled={busy || !Object.values(typed).some((v) => v.trim())} onClick={() => onAnswers(typed).then((ok) => ok && setTyped({}))}>
            Save answers
          </Button>
        </Card>
      )}

      <Card>
        <h3 className="text-lg font-bold">Client replied? Paste it here</h3>
        <p className="mb-2 text-sm text-ink-soft">Scopeline reads the whole conversation again and shows what changed.</p>
        <textarea className={field} rows={3} aria-label="Client reply" value={reply} onChange={(e) => setReply(e.target.value)} />
        <Button className="mt-3" disabled={busy || !reply.trim()} onClick={() => onReply(reply).then((ok) => ok && setReply(""))}>
          Update the brief
        </Button>
      </Card>
    </div>
  );
}
