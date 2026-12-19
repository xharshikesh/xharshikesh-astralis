import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import * as api from "./api.js";
import Client from "./Client.jsx";
import Landing, { remember } from "./Landing.jsx";
import Transcript from "./Transcript.jsx";
import Verify from "./Verify.jsx";
import Workspace from "./Workspace.jsx";
import BriefView from "./Brief.jsx";
import { buildMarks } from "./marks.js";
import { Alert, Chip, LinkButton, Logo } from "./ui.jsx";

function route() {
  const q = new URLSearchParams(window.location.search);
  if (q.get("w")) return { kind: "edit", token: q.get("w") };
  if (q.get("c")) return { kind: "client", token: q.get("c") };
  if (q.get("s")) return { kind: "view", token: q.get("s") };
  if (q.get("v")) return { kind: "verify", token: q.get("v") };
  return { kind: "home" };
}

function ReadOnly({ data, token }) {
  const [active, setActive] = useState(null);
  const marks = useMemo(() => buildMarks(data.brief), [data.brief]);
  return (
    <div className="mx-auto max-w-7xl space-y-4 p-4 md:p-6">
      <header>
        <a href="/" aria-label="Scopeline home" className="mb-1 block text-brand-deep hover:opacity-80"><Logo /></a>
        <h1 className="text-2xl font-extrabold tracking-tight md:text-3xl">{data.brief.title}</h1>
        <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-ink-soft">
          <Chip>Read-only</Chip>
          {data.signed_current && <Chip tone="green">Signed by the client</Chip>}
          <LinkButton href={api.pdfUrl(token)}>Download PDF</LinkButton>
        </p>
      </header>
      <div className="grid gap-5 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <Transcript messages={data.brief.messages} sources={data.brief.sources} marks={marks} active={active} onSelect={setActive} className="lg:sticky lg:top-4 lg:max-h-[calc(100vh-6rem)] lg:overflow-auto" />
        <BriefView brief={data.brief} active={active} onSelect={setActive} />
      </div>
    </div>
  );
}

export default function App() {
  const [where, setWhere] = useState(route);
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [starter, setStarter] = useState(null);

  const token = where.token;
  const skipLoad = useRef(null);

  const run = useCallback(async (work) => {
    setBusy(true);
    setError("");
    setStarter(null);
    try {
      const result = await work();
      setData(result);
      return true;
    } catch (e) {
      setError(e.message);
      setStarter(e.starter || null);
      return false;
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    const onPop = () => setWhere(route());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  useEffect(() => {
    if (skipLoad.current === where.token) {  // we just created it and already hold the data
      skipLoad.current = null;
      return;
    }
    setData(null);
    setError("");
    if (["edit", "client", "view"].includes(where.kind)) run(() => api.getProject(where.token));
  }, [where, run]);

  const refresh = useCallback(async () => {  // quiet background update, so the screen follows the client live
    try {
      const fresh = await api.getProject(token);
      setData((old) => (JSON.stringify(old) === JSON.stringify(fresh) ? old : fresh));
    } catch {
      /* a missed poll is fine */
    }
  }, [token]);

  useEffect(() => {
    if (where.kind === "edit" && data?.brief) remember(where.token, data.brief.title);
  }, [where, data]);

  const open = (kind, tok) => {
    window.history.pushState({}, "", `/?${kind}=${encodeURIComponent(tok)}`);
    setWhere(route());
  };

  async function create(type, messages, sources) {
    setBusy(true);
    setError("");
    setStarter(null);
    let opened = false;
    try {
      await api.analyzeStream(type, messages, sources, (made) => {
        setData(made);
        if (!opened) {  // the instant brief is on screen: go to the workspace while the AI keeps reading
          opened = true;
          remember(made.tokens.edit, made.brief.title);
          skipLoad.current = made.tokens.edit;
          window.history.pushState({}, "", `/?w=${encodeURIComponent(made.tokens.edit)}`);
          setWhere(route());
          setBusy(false);
        }
      });
    } catch (e) {
      setError(e.message);
      setStarter(e.starter || null);
    } finally {
      setBusy(false);
    }
  }

  const home = () => {
    window.history.pushState({}, "", "/");
    setWhere(route());
  };

  if (where.kind === "verify") return <Verify fingerprint={where.token} />;
  if (where.kind === "home") return <Landing busy={busy} error={error} starter={starter} onCreate={create} onOpen={(t) => open("w", t)} />;

  if (!data) {
    return (
      <main className="mx-auto max-w-xl p-8">
        {error ? <Alert>{error}</Alert> : <p role="status" className="animate-pulse">Opening…</p>}
        {error && <p className="mt-4"><a className="font-semibold text-brand-deep underline" href="/">Start a new brief</a></p>}
      </main>
    );
  }

  if (where.kind === "client") {
    return (
      <Client
        data={data}
        token={token}
        busy={busy}
        error={error}
        onSave={async (answers, decisions, comments) => {
          let ok = true;
          if (Object.keys(answers).length) ok = await run(() => api.saveAnswers(token, answers));
          if (ok && Object.keys(decisions).length) ok = await run(() => api.saveDecisions(token, decisions, comments));
          return ok;
        }}
        onSign={(name) => run(() => api.signOff(token, name))}
        onChoose={(id) => run(() => api.choosePackage(token, id))}
      />
    );
  }

  if (where.kind === "view") return <ReadOnly data={data} token={token} />;

  return (
    <Workspace
      data={data}
      busy={busy}
      error={error}
      onHome={home}
      onReply={(message) => run(() => api.sendReply(token, message))}
      onAnswers={(answers) => run(() => api.saveAnswers(token, answers))}
      onDecisions={(decisions) => run(() => api.saveDecisions(token, decisions))}
      onEstimate={(body) => run(() => api.saveEstimate(token, body))}
      onRefresh={refresh}
    />
  );
}
