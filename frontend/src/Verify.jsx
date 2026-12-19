import { useEffect, useState } from "react";
import { verify } from "./api.js";
import { Alert, Card, Chip, CopyButton, Logo, when } from "./ui.jsx";

async function sha256(text) {
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export default function Verify({ fingerprint }) {
  const [res, setRes] = useState(null);
  const [mine, setMine] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    verify(fingerprint).then(setRes).catch((e) => setError(e.message));
  }, [fingerprint]);

  useEffect(() => {
    if (!res?.found) return;
    sha256(`${res.previous}\n${res.canonical_text}`).then(setMine).catch(() => setMine("unavailable"));
  }, [res]);

  return (
    <main className="mx-auto max-w-2xl space-y-4 p-4 md:py-10">
      <header>
        <a href="/" aria-label="Scopeline home" className="block text-brand-deep hover:opacity-80"><Logo /></a>
        <h1 className="text-3xl font-extrabold tracking-tight">Check an approved brief</h1>
        <p className="mt-1 break-all font-mono text-xs text-ink-soft">{fingerprint}</p>
      </header>
      {error && <Alert>{error}</Alert>}
      {!res && !error && <p role="status" className="animate-pulse">Checking…</p>}
      {res && !res.found && <Alert>No approved brief has this fingerprint. Check that you copied all 64 characters.</Alert>}
      {res?.found && (
        <>
          <Card className={res.intact ? "border-green-mark bg-green-soft" : "border-rose-mark bg-rose-soft"}>
            <h2 className={res.intact ? "text-xl font-bold text-green-ink" : "text-xl font-bold text-rose-ink"}>
              {res.intact ? "Genuine and unchanged" : "This record has been altered"}
            </h2>
            <p className="mt-1 text-sm">
              {res.signed_by} approved version {res.version} on {when(res.signed_at)}. It agreed {res.in_scope} item(s) and left {res.not_agreed} open.
            </p>
            <p className="mt-2 flex flex-wrap gap-1.5">
              {res.package && <Chip tone="brand">Package: {res.package}</Chip>}
              <Chip tone={res.agent_log_intact ? "green" : "rose"}>{res.agent_log_intact ? `Agent log intact (${res.agent_log_events} events)` : "Agent log was altered"}</Chip>
            </p>
            {res.changed_since && <p className="mt-2 text-sm"><Chip tone="amber">Newer version exists</Chip> The brief has changed since this approval. This page proves what was approved then.</p>}
          </Card>

          <Card>
            <h3 className="text-lg font-bold">Checked again in your browser</h3>
            <p className="mt-1 text-sm">
              {mine === null ? "Calculating…" : mine === fingerprint ? (
                <span className="font-semibold text-green-ink">Match. Your browser worked out the same fingerprint from the text below.</span>
              ) : mine === "unavailable" ? "Your browser cannot calculate SHA-256 on this connection." : (
                <span className="font-semibold text-rose-ink">No match. The text below is not what was signed.</span>
              )}
            </p>
            <details className="mt-3">
              <summary className="cursor-pointer text-sm font-semibold">Check it yourself with any SHA-256 tool</summary>
              <p className="mt-2 text-sm text-ink-soft">
                The fingerprint is SHA-256 of the previous fingerprint{res.previous ? "" : " (empty for the first approval)"}, a line break, then the text below.
              </p>
              {res.previous && <p className="mt-1 break-all font-mono text-xs">previous: {res.previous}</p>}
              <pre className="scroll-quiet mt-2 max-h-64 overflow-auto whitespace-pre-wrap break-all rounded-xl bg-paper p-3 font-mono text-xs">{res.canonical_text}</pre>
              <div className="mt-2"><CopyButton label="Copy the text" text={res.canonical_text} /></div>
            </details>
            <p className="mt-3 text-xs text-ink-soft">This is a tamper-evident receipt, not a legally binding e-signature.</p>
          </Card>
        </>
      )}
    </main>
  );
}
