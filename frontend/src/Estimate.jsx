import { useState } from "react";
import { Alert, Button, Card, Chip, cx } from "./ui.jsx";

export const inr = (n) => "₹" + Math.round(n).toLocaleString("en-IN");
export const FIT = { fits: ["green", "Fits the budget"], tight: ["amber", "Tight"], over: ["rose", "Over budget"], unknown: ["slate", "No budget to compare"] };
const BAR = { fits: "bg-green-ink", tight: "bg-amber-ink", over: "bg-rose-ink", unknown: "bg-ink-soft" };

function BudgetBar({ plan }) {
  const budget = plan.budget.usable ? plan.budget.amount : null;
  const top = Math.max(...plan.packages.map((p) => p.cost[2]), budget || 0) * 1.12;
  const at = (v) => `${Math.min(100, (v / top) * 100)}%`;
  return (
    <figure>
      <div className="relative space-y-2 pb-1 pt-7" role="img" aria-label={`Package prices${budget ? ` against a budget of ${inr(budget)}` : ""}`}>
        {budget && (
          <div className="pointer-events-none absolute bottom-0 top-0 z-10 border-l-2 border-dashed border-ink" style={{ left: `calc(6.5rem + 0.5rem + (100% - 7rem) * ${Math.min(1, budget / top)})` }}>
            <span className="absolute -top-0.5 left-1 whitespace-nowrap rounded bg-surface px-1 text-xs font-semibold">Budget {inr(budget)}</span>
          </div>
        )}
        {plan.packages.map((p) => (
          <div key={p.id} className="grid grid-cols-[6.5rem_1fr] items-center gap-2">
            <span className="text-sm font-semibold">{p.label}</span>
            <div className="relative h-7 rounded bg-paper">
              <div className={cx("absolute inset-y-1 rounded opacity-70", BAR[p.fit])} style={{ left: at(p.cost[0]), width: `calc(${at(p.cost[2])} - ${at(p.cost[0])})` }} />
              <div className="absolute inset-y-0 w-0.5 bg-ink" style={{ left: at(p.cost[1]) }} title={`Likely ${inr(p.cost[1])}`} />
            </div>
          </div>
        ))}
      </div>
      <figcaption className="mt-1 text-xs text-ink-soft">Coloured bar: low to high estimate. Dark tick: likely. Dashed line: the client&rsquo;s budget.</figcaption>
    </figure>
  );
}

export default function Estimate({ data, busy, onEstimate }) {
  const plan = data.estimate;
  const [rate, setRate] = useState(plan.rate);
  const [buffer, setBuffer] = useState(plan.buffer);
  const [perDay, setPerDay] = useState(plan.hours_per_day);
  const dirty = Number(rate) !== plan.rate || Number(buffer) !== plan.buffer || Number(perDay) !== plan.hours_per_day;
  const lines = Object.fromEntries(plan.items.map((l) => [l.key, l]));
  const num = "w-24 rounded-lg border border-line bg-surface p-2 text-sm";

  return (
    <div className="space-y-4">
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="max-w-xl">
            <h3 className="text-lg font-bold">Budget Negotiator</h3>
            <p className="text-sm text-ink-soft">
              Every line below comes from something the client said. The math is visible and the numbers are yours to edit. Nothing here is invented: a request with no effort rule is listed as unpriced.
            </p>
          </div>
          {data.published ? (
            <div className="flex flex-col items-end gap-1.5">
              <Chip tone="green">Visible to the client</Chip>
              <Button variant="quiet" disabled={busy} onClick={() => onEstimate({ published: false })}>Hide from the client</Button>
            </div>
          ) : (
            <Button disabled={busy} onClick={() => onEstimate({ published: true })}>Publish packages to the client</Button>
          )}
        </div>
        <p className="mt-2 text-xs text-ink-soft">The client sees prices and what each package includes. They never see your hours, rate or formula.</p>
        {data.package_choice && <div className="mt-3"><Alert tone="green">The client chose <b>{data.package_choice.label}</b> ({inr(data.package_choice.cost[1])}).</Alert></div>}
      </Card>

      <Card>
        <h3 className="mb-1 text-lg font-bold">Packages against the budget</h3>
        {plan.budget.quote ? (
          <p className="mb-2 text-sm">
            Client said <q className="quote">{plan.budget.quote}</q>
            {plan.budget.note && <span className="text-amber-ink"> {plan.budget.note}</span>}
          </p>
        ) : (
          <p className="mb-2 text-sm text-amber-ink">{plan.budget.note}</p>
        )}
        {!plan.budget.usable && plan.budget.quote && <Alert tone="amber">{plan.budget.note}</Alert>}
        <BudgetBar plan={plan} />
      </Card>

      <div className="grid gap-3 lg:grid-cols-2">
        {plan.packages.map((p) => {
          const [tone, label] = FIT[p.fit];
          return (
            <Card key={p.id} className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-lg font-bold">{p.label}</h4>
                <Chip tone={tone}>{label}{p.gap > 0 && p.fit !== "fits" ? `: ${inr(p.gap)} over` : ""}</Chip>
              </div>
              <p className="text-2xl font-extrabold">{inr(p.cost[1])}</p>
              <p className="text-sm text-ink-soft">Range {inr(p.cost[0])} to {inr(p.cost[2])} · about {p.days} working day{p.days > 1 ? "s" : ""}</p>
              <p className="text-sm">{p.why}</p>
              <ul className="space-y-1 text-sm">
                {p.items.map((k) => (
                  <li key={k}>
                    <b>{lines[k].name}</b>
                    {lines[k].tier === "optional" && <Chip tone="amber"> optional</Chip>}
                    {lines[k].evidence[0] && <q className="quote ml-1 text-ink-soft">{lines[k].evidence[0].quote}</q>}
                  </li>
                ))}
              </ul>
            </Card>
          );
        })}
      </div>

      <Card>
        <h3 className="mb-2 text-lg font-bold">Where each number comes from</h3>
        <div className="scroll-quiet overflow-x-auto">
          <table className="w-full min-w-[34rem] text-left text-sm">
            <thead className="text-xs text-ink-soft">
              <tr><th className="py-1 pr-2">Work</th><th className="pr-2">Hours (low · likely · high)</th><th className="pr-2">Likely cost</th><th>The client said</th></tr>
            </thead>
            <tbody>
              {plan.items.map((l) => (
                <tr key={l.key} className="border-t border-line align-top">
                  <td className="py-1.5 pr-2 font-medium">{l.name} {l.tier === "optional" && <Chip tone="amber">optional</Chip>}</td>
                  <td className="pr-2">{l.hours.join(" · ")}</td>
                  <td className="pr-2">{inr(l.cost[1])}</td>
                  <td>{l.evidence.length ? l.evidence.map((e) => <q key={e.quote} className="quote mr-1">{e.quote}</q>) : <span className="text-ink-soft">Always needed</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-xs text-ink-soft">{plan.formula}. {plan.disclaimer}</p>
      </Card>

      {plan.saved.length > 0 && (
        <Card className="border-green-mark bg-green-soft">
          <h3 className="text-lg font-bold text-green-ink">Scope you avoided</h3>
          <ul className="mt-1 list-disc pl-5 text-sm">
            {plan.saved.map((s) => <li key={s.name}>{s.name}: about {inr(s.cost)} not spent, because the client said <q className="quote">{s.quote}</q></li>)}
          </ul>
        </Card>
      )}
      {plan.unpriced.length > 0 && (
        <Card className="border-amber-mark bg-amber-soft">
          <h3 className="text-lg font-bold text-amber-ink">Not priced: no effort rule yet</h3>
          <ul className="mt-1 list-disc pl-5 text-sm">
            {plan.unpriced.map((u) => <li key={u.quote}>{u.text} <q className="quote">{u.quote}</q></li>)}
          </ul>
          <p className="mt-1 text-xs">Scopeline will not guess. Price these by hand, or add a rule to <code>ratecard.json</code>.</p>
        </Card>
      )}

      <Card>
        <h3 className="mb-2 text-lg font-bold">Your numbers</h3>
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-sm font-medium">Rate per hour (₹)<input type="number" min="50" className={cx(num, "mt-1 block")} value={rate} onChange={(e) => setRate(e.target.value)} /></label>
          <label className="text-sm font-medium">Safety buffer (%)<input type="number" min="0" max="100" className={cx(num, "mt-1 block")} value={buffer} onChange={(e) => setBuffer(e.target.value)} /></label>
          <label className="text-sm font-medium">Hours a day<input type="number" min="1" max="12" className={cx(num, "mt-1 block")} value={perDay} onChange={(e) => setPerDay(e.target.value)} /></label>
          <Button disabled={busy || !dirty} onClick={() => onEstimate({ rate: Number(rate), buffer: Number(buffer), hours_per_day: Number(perDay) })}>Recalculate</Button>
        </div>
        <p className="mt-2 text-xs text-ink-soft">Changing these after the client chose a package clears their choice, so they never sign a price that moved.</p>
      </Card>
    </div>
  );
}
