import { useState } from "react";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Agent, { canon, verifyChain } from "./Agent.jsx";
import Capture, { REPLAY } from "./Capture.jsx";
import Client from "./Client.jsx";
import Landing from "./Landing.jsx";
import LivePreview from "./LivePreview.jsx";
import Workspace from "./Workspace.jsx";
import edit from "./__fixtures__/edit.json";
import editPublished from "./__fixtures__/edit_published.json";
import clientPublished from "./__fixtures__/client_published.json";
import proofpack from "./__fixtures__/proofpack.json";
import previewFx from "./__fixtures__/preview.json";
import selftestFx from "./__fixtures__/selftest.json";

const noop = () => Promise.resolve(true);
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

const mountWorkspace = (data = edit, extra = {}) =>
  render(<Workspace data={data} busy={false} error="" onReply={noop} onAnswers={noop} onDecisions={noop} onEstimate={noop} onRefresh={() => {}} onHome={() => {}} {...extra} />);

describe("Estimate tab (Budget Negotiator)", () => {
  it("shows packages, where every number comes from, and publishes on request", () => {
    const onEstimate = vi.fn(noop);
    mountWorkspace(edit, { onEstimate });
    fireEvent.click(screen.getByRole("tab", { name: "Estimate" }));
    expect(screen.getByText("Budget Negotiator")).toBeTruthy();
    expect(screen.getAllByText(/Over budget|Tight|Fits the budget/).length).toBeGreaterThan(0);
    expect(screen.getByText("Where each number comes from")).toBeTruthy();
    expect(screen.getByText(/cost = hours × 600/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Publish packages to the client" }));
    expect(onEstimate).toHaveBeenCalledWith({ published: true });
  });

  it("shows the telemetry strip with the measured first-brief time", () => {
    mountWorkspace();
    expect(screen.getByText("First brief 61 ms")).toBeTruthy();
    expect(screen.getByText(/AI live · 2.4 s/)).toBeTruthy();
  });
});

describe("Agent tab (mission control and flight recorder)", () => {
  it("lists who owns each step", () => {
    mountWorkspace();
    fireEvent.click(screen.getByRole("tab", { name: "Agent" }));
    expect(screen.getByText("Scope Agent: mission control")).toBeTruthy();
    expect(screen.getAllByText("Needs you").length).toBeGreaterThan(0);
    expect(screen.getByText("Waiting for the client to approve")).toBeTruthy();
  });

  it("recomputes the Python-written hash chain in the browser", async () => {
    expect(canon({ b: 1, a: [2, { d: 1, c: "é" }] })).toBe('{"a":[2,{"c":"é","d":1}],"b":1}');
    const ok = await verifyChain(proofpack.trace);
    expect(ok.ok).toBe(true);
    expect(ok.count).toBe(proofpack.trace.length);
  });

  it("catches a tampered event", async () => {
    const bad = JSON.parse(JSON.stringify(proofpack.trace));
    bad[4].summary = { ...bad[4].summary, verified: 99 };
    const result = await verifyChain(bad);
    expect(result.ok).toBe(false);
    expect(result.brokenAt).toBe(5);
  });

  it("the check button downloads the proof pack and reports the result", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, json: async () => proofpack })));
    render(<Agent data={editPublished} onGo={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: /Check the whole recorder/ }));
    await waitFor(() => expect(screen.getByText(/recomputed all \d+ hashes from scratch/)).toBeTruthy());
  });
});

describe("Client portal packages", () => {
  const mount = (extra = {}) => render(<Client data={clientPublished} token="t" busy={false} error="" onSave={noop} onSign={noop} onChoose={noop} {...extra} />);

  it("shows prices and the client's own words, never hours or rate", () => {
    mount();
    expect(screen.getByText("Choose a package")).toBeTruthy();
    expect(screen.getAllByRole("button", { name: /^Choose / }).length).toBeGreaterThan(0);
    expect(document.body.textContent).not.toMatch(/Hours \(low|Rate per hour|cost = hours/);
  });

  it("blocks approval until a package is chosen, then calls onChoose", () => {
    const onChoose = vi.fn(noop);
    mount({ onChoose });
    fireEvent.change(screen.getByLabelText("Your full name"), { target: { value: "Meera Shah" } });
    fireEvent.click(screen.getByRole("checkbox"));
    expect(screen.getByRole("button", { name: "Approve this brief" }).disabled).toBe(true);
    expect(screen.getByText("Please choose a package above first.")).toBeTruthy();
    fireEvent.click(screen.getAllByRole("button", { name: /^Choose / })[0]);
    expect(onChoose).toHaveBeenCalled();
  });
});

describe("Live capture", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn(async (url) => ({ ok: true, json: async () => (String(url).includes("preview") ? previewFx : String(url).includes("selftest") ? selftestFx : String(url).includes("examples") ? [] : { ai: false }) })));
  });

  it("the live preview shows the brief building, with timing and a forming price", async () => {
    render(<LivePreview text="I need a website for my bakery. Budget is around 20k." type="website" />);
    await waitFor(() => expect(screen.getByText("Your brief, live")).toBeTruthy());
    expect(screen.getByText(/no AI · nothing saved/)).toBeTruthy();
    expect(screen.getByText(/Price forming/)).toBeTruthy();
  });

  it("the voice-note replay types itself word by word and feeds the live preview", async () => {
    vi.useFakeTimers();
    let text = "";
    const Host = () => {
      const [t, setT] = useState("");
      text = t;
      return <Capture text={t} setText={setT} setSource={() => {}} />;
    };
    render(<Host />);
    fireEvent.click(screen.getByRole("button", { name: "Replay a voice note" }));
    await act(async () => { vi.advanceTimersByTime(90 * 5); });
    expect(text.split(" ").length).toBe(5);
    await act(async () => { vi.advanceTimersByTime(90 * 200); });
    expect(text).toBe(REPLAY);
    expect(screen.getByText(/simulated speech/)).toBeTruthy();
  });

  it("uploading a voice note sends the raw file to the server and fills in the text", async () => {
    const calls = [];
    vi.stubGlobal("fetch", vi.fn(async (url, opts) => { calls.push([String(url), opts?.headers?.["Content-Type"]]); return { ok: true, json: async () => ({ text: "need a website for my shop", ms: 1800, source: "live" }) }; }));
    let sourceSeen = "";
    const Host = () => {
      const [t, setT] = useState("");
      return (<><Capture text={t} setText={setT} setSource={(s) => (sourceSeen = s)} /><output>{t}</output></>);
    };
    render(<Host />);
    const input = document.querySelector('input[type="file"]');
    fireEvent.change(input, { target: { files: [new File(["abc"], "note.ogg", { type: "audio/ogg" })] } });
    await waitFor(() => expect(screen.getByText("need a website for my shop")).toBeTruthy());
    expect(calls[0]).toEqual(["/api/transcribe", "audio/ogg"]);
    expect(sourceSeen).toBe("voice");
    expect(screen.getByText(/Check every line/)).toBeTruthy();
  });

  it("the landing page shows the live brief once there is text", async () => {
    render(<Landing busy={false} error="" starter={null} onCreate={() => {}} onOpen={() => {}} />);
    fireEvent.change(screen.getByLabelText("The client’s message"), { target: { value: "I need a website for my bakery. Budget is around 20k." } });
    await waitFor(() => expect(screen.getByText("Your brief, live")).toBeTruthy(), { timeout: 2000 });
  });
});

describe("Resilience", () => {
  it("a broken attack report cannot blank the landing page", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, json: async () => ({ ai: false }) })));
    render(<Landing busy={false} error="" starter={null} onCreate={() => {}} onOpen={() => {}} />);
    expect(screen.getByText(/Turn project ideas into/)).toBeTruthy();
    await waitFor(() => expect(screen.getByText(/attack report did not load/)).toBeTruthy());
  });
});
