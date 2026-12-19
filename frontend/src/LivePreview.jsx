import { useEffect, useMemo, useRef, useState } from "react";
import { Readiness } from "./Brief.jsx";
import Transcript from "./Transcript.jsx";
import { preview } from "./api.js";
import { buildMarks } from "./marks.js";
import { Card, Chip } from "./ui.jsx";

const inr = (n) => "₹" + Math.round(n).toLocaleString("en-IN");

// The brief as the client types or speaks. Rule engine only, nothing saved, no AI.
export default function LivePreview({ text, type }) {
  const [res, setRes] = useState(null);
  const [error, setError] = useState("");
  const turn = useRef(0);

  useEffect(() => {
    const mine = ++turn.current;
    const wait = setTimeout(async () => {
      try {
        const r = await preview(type, text);
        if (mine === turn.current) {
          setRes(r);
          setError("");
        }
      } catch (e) {
        if (mine === turn.current) setError(e.message);
      }
    }, 200);
    return () => clearTimeout(wait);
  }, [text, type]);

  const brief = res?.brief;
  const marks = useMemo(() => (brief ? buildMarks(brief) : []), [brief]);
  if (error) return <p role="alert" className="text-sm text-rose-ink">{error}</p>;
  if (!brief) return null;
  const plan = res.estimate;
  const best = plan?.packages?.[0];
  return (
    <Card className="space-y-3" aria-label="Live brief">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-bold">Your brief, live</h2>
        <span className="flex gap-1.5">
          <Chip tone="green" title="Plain code reading your words. No AI, nothing saved.">{res.ms} ms</Chip>
          <Chip>no AI · nothing saved</Chip>
        </span>
      </div>
      <Readiness readiness={brief.readiness} />
      <Transcript messages={[text]} marks={marks} />
      <p className="text-sm">
        <b>{brief.confirmed.length}</b> confirmed · <b>{brief.assumed.length}</b> assumed · <b>{brief.missing.length}</b> still open
      </p>
      {brief.missing.length > 0 && (
        <ul className="list-disc space-y-0.5 pl-5 text-sm">
          {brief.missing.slice(0, 3).map((m) => <li key={m.id}>{m.question}</li>)}
        </ul>
      )}
      {best && brief.confirmed.length > 1 && (
        <p className="rounded-lg bg-paper p-2 text-sm">
          Price forming: <b>{best.label}</b> about <b>{inr(best.cost[1])}</b>
          {plan.budget.usable && <> against a budget of {inr(plan.budget.amount)} ({best.fit === "fits" ? "fits" : best.fit === "tight" ? "tight" : "over"})</>}
        </p>
      )}
    </Card>
  );
}
