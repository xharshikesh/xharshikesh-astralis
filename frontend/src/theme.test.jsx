import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { ThemeSwitcher, applyTheme, readTheme } from "./theme.jsx";

beforeEach(() => { localStorage.clear(); delete document.documentElement.dataset.theme; });
afterEach(cleanup);

describe("theme switcher", () => {
  it("defaults to the professional theme", () => {
    expect(readTheme()).toBe("pro");
    render(<ThemeSwitcher />);
    expect(document.documentElement.dataset.theme).toBe("pro");
  });

  it("switches to gamer, persists it, and ignores junk values", () => {
    render(<ThemeSwitcher />);
    fireEvent.click(screen.getByRole("button", { name: /change theme/i }));
    fireEvent.click(screen.getByRole("radio", { name: /gamer/i }));
    expect(document.documentElement.dataset.theme).toBe("gamer");
    expect(localStorage.getItem("scopeline.theme")).toBe("gamer");
    expect(readTheme()).toBe("gamer");
    localStorage.setItem("scopeline.theme", "<script>");
    expect(readTheme()).toBe("pro");
  });

  it("closes on Escape and falls back for unknown ids", () => {
    render(<ThemeSwitcher />);
    fireEvent.click(screen.getByRole("button", { name: /change theme/i }));
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("radiogroup")).toBeNull();
    applyTheme("nope");
    expect(document.documentElement.dataset.theme).toBe("pro");
  });
});
