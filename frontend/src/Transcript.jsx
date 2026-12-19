import { useEffect, useRef } from "react";
import { segments } from "./marks.js";
import { cx } from "./ui.jsx";

const FROM = { voice: " · from a voice note", screenshot: " · from a screenshot" };

export default function Transcript({ messages, marks, active, onSelect, className, sources = [] }) {
  const box = useRef(null);

  useEffect(() => {
    if (!active || !box.current) return;
    const target = box.current.querySelector(`[data-ids~="${active}"]`);
    const calm = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
    target?.scrollIntoView?.({ block: "center", behavior: calm ? "auto" : "smooth" });
  }, [active]);

  return (
    <div ref={box} className={cx("scroll-quiet space-y-4", className)}>
      {messages.map((text, number) => (
        <div key={number}>
          <p className="mb-1 text-xs font-medium text-ink-soft">Client message {number + 1}{FROM[sources[number]] || ""}</p>
          <p className="whitespace-pre-wrap rounded-2xl rounded-tl-sm border border-line bg-surface px-4 py-3 font-serif text-[15px] leading-7">
            {segments(text, marks.filter((m) => m.message === number), active).map((s, i) =>
              s.tone ? (
                <mark
                  key={i}
                  className="mark"
                  role="button"
                  tabIndex={0}
                  data-tone={s.tone}
                  data-ids={s.ids.join(" ")}
                  data-active={s.active}
                  onClick={() => onSelect?.(s.ids[0])}
                  onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onSelect?.(s.ids[0]))}
                >
                  {s.text}
                </mark>
              ) : (
                <span key={i}>{s.text}</span>
              ),
            )}
          </p>
        </div>
      ))}
    </div>
  );
}
