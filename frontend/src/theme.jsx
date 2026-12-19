import { useEffect, useRef, useState } from "react";

export const THEMES = [
  { id: "pro", name: "Professional", hint: "Dark teal, lime accent, soft motion", meta: "#0c2a2d", swatch: ["#0e3638", "#d7f23c", "#f97316"] },
  { id: "gamer", name: "Gamer", hint: "Neon dark, animated grid", meta: "#070816", swatch: ["#22d3ee", "#070816", "#e879f9"] },
];

const KEY = "scopeline.theme";

export function readTheme() {
  try {
    const saved = localStorage.getItem(KEY);
    if (THEMES.some((t) => t.id === saved)) return saved;
  } catch {
    /* private mode */
  }
  return "pro";
}

export function applyTheme(id) {
  const theme = THEMES.find((t) => t.id === id) || THEMES[0];
  document.documentElement.dataset.theme = theme.id;
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", theme.meta);
  try {
    localStorage.setItem(KEY, theme.id);
  } catch {
    /* private mode */
  }
}

/** Decorative animated backdrop. Pure CSS, hidden from assistive tech, off for reduced motion. */
export function Backdrop() {
  return (
    <div className="fx-bg" aria-hidden="true">
      <span className="fx-orb fx-orb-a" />
      <span className="fx-orb fx-orb-b" />
      <span className="fx-orb fx-orb-c" />
      <span className="fx-grid" />
      <span className="fx-scan" />
    </div>
  );
}

export function ThemeSwitcher() {
  const [theme, setTheme] = useState(readTheme);
  const [open, setOpen] = useState(false);
  const box = useRef(null);

  useEffect(() => applyTheme(theme), [theme]);

  useEffect(() => {
    if (!open) return undefined;
    const away = (e) => box.current && !box.current.contains(e.target) && setOpen(false);
    const esc = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);

  const current = THEMES.find((t) => t.id === theme) || THEMES[0];

  return (
    <div ref={box} className="theme-switch fixed bottom-4 right-4 z-50 print:hidden">
      {open && (
        <div role="radiogroup" aria-label="Interface theme" className="theme-pop mb-2 w-64 rounded-2xl border border-line bg-surface p-2 shadow-xl">
          <p className="px-2 pb-1 pt-1 text-xs font-semibold uppercase tracking-wide text-ink-soft">Interface theme</p>
          {THEMES.map((t) => (
            <button
              key={t.id}
              type="button"
              role="radio"
              aria-checked={theme === t.id}
              onClick={() => { setTheme(t.id); setOpen(false); }}
              className={`flex w-full items-center gap-3 rounded-xl px-2 py-2 text-left transition-colors hover:bg-brand-soft ${theme === t.id ? "bg-brand-soft" : ""}`}
            >
              <span className="flex -space-x-1.5" aria-hidden="true">
                {t.swatch.map((c) => <span key={c} className="h-5 w-5 rounded-full border border-line" style={{ background: c }} />)}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-semibold text-ink">{t.name}</span>
                <span className="block text-xs text-ink-soft">{t.hint}</span>
              </span>
              {theme === t.id && <span className="text-sm font-bold text-brand-deep" aria-hidden="true">✓</span>}
            </button>
          ))}
        </div>
      )}
      <button
        type="button"
        aria-haspopup="true"
        aria-expanded={open}
        aria-label={`Change theme. Current: ${current.name}`}
        onClick={() => setOpen((o) => !o)}
        className="theme-fab ml-auto flex items-center gap-2 rounded-full border border-line bg-surface px-3.5 py-2 text-sm font-semibold text-ink shadow-lg"
      >
        <span aria-hidden="true">{theme === "gamer" ? "🎮" : "🎨"}</span>
        <span className="hidden sm:inline">{current.name}</span>
      </button>
    </div>
  );
}
