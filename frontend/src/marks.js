// Turns a brief into highlight marks over the client's messages.
export function buildMarks(brief) {
  const marks = [];
  const add = (id, ev, tone) => ev && marks.push({ id, message: ev.message, start: ev.start, end: ev.end, tone });
  brief.confirmed.forEach((i) => add(i.id, i.evidence, "green"));
  brief.excluded.forEach((i) => add(i.id, i.evidence, "slate"));
  brief.assumed.forEach((i) => add(i.id, i.evidence, "amber"));
  brief.conflicts.forEach((c, n) => {
    add(`k${n}n`, c.newer, "rose");
    add(`k${n}o`, c.older, "rose");
  });
  return marks;
}

// Split one message into pieces so overlapping marks all show.
export function segments(text, marks, active) {
  const points = new Set([0, text.length]);
  marks.forEach((m) => {
    points.add(Math.max(0, m.start));
    points.add(Math.min(text.length, m.end));
  });
  const sorted = [...points].sort((a, b) => a - b);
  const out = [];
  for (let i = 0; i < sorted.length - 1; i++) {
    const [a, b] = [sorted[i], sorted[i + 1]];
    const cover = marks.filter((m) => m.start <= a && m.end >= b);
    const lead = cover.find((m) => m.id === active) || cover[0];
    out.push({ text: text.slice(a, b), ids: cover.map((m) => m.id), tone: lead?.tone, active: cover.some((m) => m.id === active) });
  }
  return out;
}
