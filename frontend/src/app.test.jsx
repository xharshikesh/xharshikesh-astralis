import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import Ask from "./Ask.jsx";
import Client from "./Client.jsx";
import History from "./History.jsx";
import Verify from "./Verify.jsx";
import Workspace from "./Workspace.jsx";
import edit from "./__fixtures__/edit.json";
import editChanged from "./__fixtures__/edit_changed.json";
import client from "./__fixtures__/client.json";
import clientChanged from "./__fixtures__/client_changed.json";
import verifyFx from "./__fixtures__/verify.json";
import selftestFx from "./__fixtures__/selftest.json";
import proofFx from "./__fixtures__/proof.json";
import FoolIt from "./FoolIt.jsx";

const noop = () => Promise.resolve(true);
afterEach(cleanup);

describe("Workspace", () => {
  const mount = (data = edit) => render(<Workspace data={data} busy={false} error="" onReply={noop} onAnswers={noop} onDecisions={noop} onHome={() => {}} />);

  it("shows the lanes, the readiness verdict and the highlighted client words", () => {
    mount();
    expect(screen.getByText("Don’t quote yet")).toBeTruthy();
    expect(screen.getByRole("heading", { name: /Confirmed/ })).toBeTruthy();
    const mark = screen.getByText("modern and clean", { selector: "mark" });
    expect(mark.getAttribute("data-tone")).toBe("green");
  });

  it("clicking a confirmed item activates its highlight in the transcript", () => {
    mount();
    fireEvent.click(screen.getByText("Customers can order online"));
    const mark = screen.getByText("order online", { selector: "mark" });
    expect(mark.getAttribute("data-active")).toBe("true");
  });

  it("clicking a highlight in the transcript activates the matching item", () => {
    mount();
    fireEvent.click(screen.getByText("modern and clean", { selector: "mark" }));
    const row = screen.getByText("Modern and clean look").closest("li");
    expect(row.className).toContain("border-ink");
  });

  it("flags the budget as partly answered with a sharper question", () => {
    mount();
    expect(screen.getAllByText("Partly answered").length).toBeGreaterThan(0);
    expect(screen.getByText(/Is that in rupees/)).toBeTruthy();
  });

  it("shows a change request after sign-off", () => {
    mount(editChanged);
    fireEvent.click(screen.getByRole("tab", { name: "History" }));
    expect(screen.getByText(/Change request: this was not in the signed brief/)).toBeTruthy();
  });

  it("the proof tab shows the trust report and the attack box", () => {
    mount();
    fireEvent.click(screen.getByRole("tab", { name: "Proof" }));
    expect(screen.getByText("Trust report for this brief")).toBeTruthy();
    expect(screen.getByLabelText("The AI’s claim")).toBeTruthy();
  });
});

describe("Ask the client", () => {
  it("builds a WhatsApp message with numbered questions and the client link, and switches to Hinglish", () => {
    render(<Ask data={edit} busy={false} onAnswers={noop} onReply={noop} />);
    const preview = screen.getByLabelText("Message preview");
    expect(preview.textContent).toContain("1. Do customers need to pay online");
    expect(preview.textContent).toContain(`/?c=${edit.tokens.client}`);
    fireEvent.click(screen.getByRole("button", { name: "Hinglish" }));
    expect(screen.getByLabelText("Message preview").textContent).toContain("Kya customers ko online payment");
  });
});

describe("History", () => {
  it("lists agreements and activity", () => {
    render(<History data={editChanged} />);
    expect(screen.getAllByText(/Meera Shah/).length).toBeGreaterThan(0);
    expect(screen.getByText("Agreements")).toBeTruthy();
  });
});

describe("Client portal", () => {
  const mount = (data = client) => render(<Client data={data} token="t" busy={false} error="" onSave={noop} onSign={noop} />);

  it("keeps Approve disabled until name and agreement are given", () => {
    mount();
    const approve = screen.getByRole("button", { name: "Approve this brief" });
    expect(approve.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText("Your full name"), { target: { value: "Meera Shah" } });
    fireEvent.click(screen.getByRole("checkbox"));
    expect(approve.disabled).toBe(false);
  });

  it("blocks approval when a guess is marked not right", () => {
    mount();
    fireEvent.click(screen.getAllByRole("button", { name: "Not right" })[0]);
    fireEvent.change(screen.getByLabelText("Your full name"), { target: { value: "Meera Shah" } });
    fireEvent.click(screen.getByRole("checkbox"));
    expect(screen.getByRole("button", { name: "Approve this brief" }).disabled).toBe(true);
    expect(screen.getByRole("alert").textContent).toContain("not right");
  });

  it("never shows developer-only readiness data", () => {
    mount();
    expect(screen.queryByText(/Don’t quote yet/)).toBeNull();
  });

  it("shows what is new after signing", () => {
    mount(clientChanged);
    expect(screen.getByText("New since you approved")).toBeTruthy();
  });
});

describe("Verify", () => {
  it("recomputes the fingerprint in the browser and reports a match", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, json: async () => verifyFx })));
    const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`${verifyFx.previous}\n${verifyFx.canonical_text}`));
    const real = [...new Uint8Array(bytes)].map((b) => b.toString(16).padStart(2, "0")).join("");
    render(<Verify fingerprint={real} />);
    await waitFor(() => expect(screen.getByText("Genuine and unchanged")).toBeTruthy());
    await waitFor(() => expect(screen.getByText(/Match\. Your browser worked out the same fingerprint/)).toBeTruthy());
  });
});

describe("Verify (tampered)", () => {
  it("reports no match when the signed text differs from the fingerprint", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, json: async () => verifyFx })));
    render(<Verify fingerprint={"b".repeat(64)} />);
    await waitFor(() => expect(screen.getByText(/No match\. The text below is not what was signed/)).toBeTruthy());
  });
});

describe("Try to fool it", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn(async (url) => ({ ok: true, json: async () => (String(url).includes("selftest") ? selftestFx : proofFx) })));
  });

  it("runs the live attacks and judges a custom claim", async () => {
    render(<FoolIt />);
    await waitFor(() => expect(screen.getByText(`${selftestFx.passed} of ${selftestFx.total} blocked`)).toBeTruthy());
    fireEvent.click(screen.getByRole("button", { name: "Judge this claim" }));
    await waitFor(() => expect(screen.getByText("Demoted to Assumed")).toBeTruthy());
  });
});
