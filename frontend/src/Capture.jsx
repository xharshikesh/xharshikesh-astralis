import { useEffect, useRef, useState } from "react";
import { transcribe } from "./api.js";
import { Button, Chip } from "./ui.jsx";

// A recorded-style Hinglish voice note, replayed word by word. Labelled as a replay: it is NOT real speech.
export const REPLAY =
  "Hi bhaiya, mujhe apni bakery ke liye ek website chahiye. Modern aur clean dikhni chahiye, aur customers online order kar sakein. Anniversary sale se pehle live chahiye. Budget around 20k hai. Payment nahi chahiye.";

export default function Capture({ text, setText, setSource, disabled }) {
  const SR = typeof window !== "undefined" ? window.SpeechRecognition || window.webkitSpeechRecognition : null;
  const [listening, setListening] = useState(false);
  const [lang, setLang] = useState("en-IN");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const recognition = useRef(null);
  const timer = useRef(null);

  useEffect(() => () => {
    recognition.current?.stop?.();
    clearInterval(timer.current);
  }, []);

  function listen() {
    if (listening) return recognition.current?.stop();
    const rec = new SR();
    rec.lang = lang;
    rec.continuous = true;
    rec.interimResults = true;
    const base = text.trim() ? text.trim() + " " : "";
    let spoken = "";
    rec.onresult = (e) => {
      let interim = "";
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const r = e.results[i];
        if (r.isFinal) spoken += r[0].transcript + " ";
        else interim += r[0].transcript;
      }
      setText(base + spoken + interim);
    };
    rec.onerror = (e) => setNote(e.error === "not-allowed" ? "The microphone is blocked. Allow it in the address bar, or type instead." : `Listening stopped (${e.error}).`);
    rec.onend = () => setListening(false);
    recognition.current = rec;
    setSource("voice");
    setNote("Listening. The brief builds on the right as you speak.");
    setListening(true);
    rec.start();
  }

  function replay() {
    clearInterval(timer.current);
    const words = REPLAY.split(" ");
    let n = 0;
    setSource("typed");
    setText("");
    setNote("Demo replay of a voice note (simulated speech, so it works without a microphone).");
    timer.current = setInterval(() => {
      n += 1;
      setText(words.slice(0, n).join(" "));
      if (n >= words.length) clearInterval(timer.current);
    }, 90);
  }

  async function onFile(e) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setBusy(true);
    setNote("");
    try {
      const r = await transcribe(file);
      setText(r.text);
      setSource(file.type.startsWith("image/") ? "screenshot" : "voice");
      setNote(`Transcribed in ${(r.ms / 1000).toFixed(1)} s (${r.source}). Check every line: quotes are proved against THIS text, so it must match what the client said.`);
    } catch (err) {
      setNote(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        {SR && (
          <>
            <Button variant={listening ? "primary" : "quiet"} disabled={disabled} onClick={listen} aria-pressed={listening}>
              {listening ? "Stop listening" : "Speak the request"}
            </Button>
            <select aria-label="Spoken language" className="rounded-lg border border-line bg-surface p-2 text-sm" value={lang} onChange={(e) => setLang(e.target.value)} disabled={listening}>
              <option value="en-IN">English (India)</option>
              <option value="hi-IN">Hindi</option>
            </select>
          </>
        )}
        <Button variant="quiet" disabled={disabled} onClick={replay}>Replay a voice note</Button>
        <label className="inline-flex cursor-pointer items-center rounded-lg border border-line bg-surface px-4 py-2 text-sm font-semibold hover:bg-brand-soft">
          {busy ? "Reading the file…" : "Upload voice note or screenshot"}
          <input type="file" accept="audio/*,image/*" className="sr-only" onChange={onFile} disabled={disabled || busy} />
        </label>
        {listening && <Chip tone="rose">● Listening</Chip>}
      </div>
      {!SR && <p className="text-xs text-ink-soft">Live speech needs Chrome or Edge. Replay and upload work in any browser.</p>}
      {note && <p role="status" className="text-sm text-ink-soft">{note}</p>}
    </div>
  );
}
