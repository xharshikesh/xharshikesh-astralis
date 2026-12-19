import { useState } from "react";

export const cx = (...parts) => parts.filter(Boolean).join(" ");

export const TONE = {
  green: { chip: "bg-green-soft text-green-ink border-green-mark", bar: "border-green-ink", quote: "bg-green-soft text-green-ink" },
  amber: { chip: "bg-amber-soft text-amber-ink border-amber-mark", bar: "border-amber-ink", quote: "bg-amber-soft text-amber-ink" },
  rose: { chip: "bg-rose-soft text-rose-ink border-rose-mark", bar: "border-rose-ink", quote: "bg-rose-soft text-rose-ink" },
  slate: { chip: "bg-slate-soft text-slate-ink border-slate-mark", bar: "border-slate-ink", quote: "bg-slate-soft text-slate-ink" },
  brand: { chip: "bg-brand-soft text-brand-deep border-brand/30", bar: "border-brand", quote: "bg-brand-soft text-brand-deep" },
};

export function Logo({ className }) {
  return (
    <span className={cx("inline-flex items-center gap-2 font-display text-lg font-extrabold tracking-tight", className)}>
      <svg className="logo-mark" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" aria-hidden="true">
        <path d="M4 7h11M9 12h11M4 17h11" />
      </svg>
      Scopeline
    </span>
  );
}

export function Chip({ tone = "slate", children, title }) {
  return (
    <span title={title} className={cx("inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium", TONE[tone].chip)}>
      {children}
    </span>
  );
}

const BUTTON = {
  primary: "bg-brand text-on-brand hover:bg-brand-deep disabled:opacity-50",
  quiet: "border border-line bg-surface text-ink hover:bg-brand-soft disabled:opacity-50",
  ghost: "text-brand-deep underline-offset-2 hover:underline disabled:opacity-50",
};

export function Button({ variant = "primary", className, ...props }) {
  return (
    <button
      type="button"
      className={cx("btn-fx inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition-colors", BUTTON[variant], className)}
      {...props}
    />
  );
}

export function LinkButton({ variant = "quiet", className, ...props }) {
  return (
    <a className={cx("btn-fx inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition-colors", BUTTON[variant], className)} {...props} />
  );
}

export function CopyButton({ label, text, variant = "quiet", className }) {
  const [done, setDone] = useState(false);
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      window.prompt("Copy this text:", text);
    }
    setDone(true);
    setTimeout(() => setDone(false), 1800);
  }
  return (
    <Button variant={variant} className={className} onClick={copy} aria-live="polite">
      {done ? "Copied" : label}
    </Button>
  );
}

export function Alert({ tone = "rose", children }) {
  return (
    <p role="alert" className={cx("rounded-lg border p-3 text-sm", TONE[tone].chip)}>
      {children}
    </p>
  );
}

export function Card({ className, children, ...props }) {
  return (
    <section className={cx("card-fx rounded-2xl border border-line bg-surface p-5", className)} {...props}>
      {children}
    </section>
  );
}

export const when = (iso) =>
  iso ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "";

export const IMPACT_LABEL = { cost: "Cost", timeline: "Timeline", scope: "Scope" };
export const level = (priority) => (priority >= 9 ? ["High", "rose"] : priority >= 6 ? ["Medium", "amber"] : ["Low", "brand"]);
