"""Turns a brief into a designed PDF a developer and a client can both read and sign."""
from datetime import date
from pathlib import Path

from fpdf import FPDF

FONTS = Path(__file__).parent / "fonts"

INK, GREY, LINE = (28, 25, 23), (115, 110, 105), (228, 226, 223)
NAVY, WHITE = (30, 27, 75), (255, 255, 255)
GREEN, GREEN_BG = (4, 120, 87), (236, 253, 245)
AMBER, AMBER_BG = (180, 83, 9), (255, 251, 235)
RED, RED_BG = (190, 18, 60), (255, 241, 242)
BLUE, BLUE_BG = (67, 56, 202), (238, 242, 255)
SLATE, SLATE_BG = (60, 70, 88), (238, 241, 246)

LEFT, WIDTH = 15, 180  # page margins in mm


class BriefPDF(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("dv", "", 8)
        self.set_text_color(*GREY)
        self.cell(90, 5, "Scopeline project brief")
        self.cell(90, 5, f"Page {self.page_no()} of {{nb}}", align="R")

    def style(self, size=10, bold=False, colour=INK):
        self.set_font("dv", "B" if bold else "", size)
        self.set_text_color(*colour)

    def room(self, height):
        if self.get_y() + height > self.h - 18:
            self.add_page()

    def height_of(self, text, width, size, bold=False):
        self.style(size, bold)
        lines = self.multi_cell(width, size * 0.52, text, dry_run=True, output="LINES")
        return len(lines) * size * 0.52

    def write_at(self, x, y, width, text, size=10, bold=False, colour=INK):
        self.style(size, bold, colour)
        self.set_xy(x, y)
        self.multi_cell(width, size * 0.52, text, align="L")
        return self.get_y()

    def heading(self, title, subtitle, colour):
        self.room(32)
        self.ln(5)
        y = self.get_y()
        self.set_fill_color(*colour)
        self.rect(LEFT, y + 0.5, 2, 10, "F")
        self.write_at(LEFT + 5, y, WIDTH - 5, title, 13, True)
        self.write_at(LEFT + 5, y + 6.5, WIDTH - 5, subtitle, 8.5, colour=GREY)
        self.set_y(y + 15)

    def card(self, title, detail, colour, fill, tag=""):
        text_width = WIDTH - (34 if tag else 10)
        title_h = self.height_of(title, text_width, 10, True)
        detail_h = self.height_of(detail, text_width, 9) + 1.5 if detail else 0
        height = title_h + detail_h + 6
        self.room(height)
        y = self.get_y()
        self.set_fill_color(*fill)
        self.rect(LEFT, y, WIDTH, height, "F")
        self.set_fill_color(*colour)
        self.rect(LEFT, y, 1.2, height, "F")
        end = self.write_at(LEFT + 5, y + 3, text_width, title, 10, True)
        if detail:
            self.write_at(LEFT + 5, end + 1.5, text_width, detail, 9, colour=colour)
        if tag:
            self.style(7.5, True, WHITE)
            self.set_fill_color(*colour)
            self.set_xy(LEFT + WIDTH - 24, y + 3)
            self.cell(20, 5, tag, align="C", fill=True)
        self.set_y(y + height + 2)

    def checkbox_row(self, text, ticked=False):
        height = self.height_of(text, WIDTH - 10, 10) + 4
        self.room(height)
        y = self.get_y()
        self.set_draw_color(*GREY)
        self.rect(LEFT + 1, y + 1, 3.5, 3.5)
        if ticked:
            self.set_draw_color(*GREEN)
            self.line(LEFT + 1.6, y + 2.9, LEFT + 2.7, y + 4.1)
            self.line(LEFT + 2.7, y + 4.1, LEFT + 4.2, y + 1.4)
        self.write_at(LEFT + 8, y, WIDTH - 10, text, 10)
        self.set_draw_color(*LINE)
        self.line(LEFT, y + height - 1.5, LEFT + WIDTH, y + height - 1.5)
        self.set_y(y + height)


def level(priority):
    if priority >= 9:
        return "HIGH", RED, RED_BG
    if priority >= 6:
        return "MEDIUM", AMBER, AMBER_BG
    return "LOW", BLUE, BLUE_BG


def _source_note(item):
    where = f"Message {item['evidence']['message'] + 1}" if item.get("evidence") else "Typed answer"
    checks = "2 independent checks" if len(item.get("source", [])) > 1 else "1 check"
    return f"{where} · {checks}"


def make_pdf(brief: dict, signoff: dict | None = None, base_url: str = "", package: dict | None = None) -> bytes:
    pdf = BriefPDF()
    pdf.set_margins(LEFT, 15, LEFT)
    pdf.set_auto_page_break(True, margin=15)
    pdf.c_margin = 0
    pdf.add_font("dv", "", str(FONTS / "DejaVuSans.ttf"))
    pdf.add_font("dv", "B", str(FONTS / "DejaVuSans-Bold.ttf"))
    pdf.add_page()

    confirmed, excluded, assumed, missing = brief["confirmed"], brief["excluded"], brief["assumed"], brief["missing"]
    kind = "Website" if brief["project_type"] == "website" else "Web app"
    ready = brief["readiness"]

    pdf.set_fill_color(*NAVY)
    pdf.rect(0, 0, 210, 40, "F")
    pdf.write_at(LEFT, 9, WIDTH, "SCOPELINE", 9, True, (165, 180, 252))
    pdf.write_at(LEFT, 16, WIDTH, f"{kind} Project Brief", 22, True, WHITE)
    pdf.write_at(LEFT, 30, WIDTH, f"Prepared on {date.today():%d %B %Y}", 9, colour=(199, 210, 254))

    tiles = [(len(confirmed), "In scope", GREEN, GREEN_BG), (len(assumed), "Assumed", AMBER, AMBER_BG),
             (len(missing), "Open", RED, RED_BG), (len(excluded), "Not included", SLATE, SLATE_BG)]
    for i, (number, label, colour, fill) in enumerate(tiles):
        x = LEFT + i * 46
        pdf.set_fill_color(*fill)
        pdf.rect(x, 46, 43, 22, "F")
        pdf.write_at(x + 4, 49, 36, str(number), 20, True, colour)
        pdf.write_at(x + 4, 61, 36, label, 9, colour=colour)
    pdf.set_y(72)

    band_colour = {"not_ready": (RED, RED_BG), "rough": (AMBER, AMBER_BG), "ready": (GREEN, GREEN_BG)}[ready["band"]]
    pdf.card(f"{ready['label']}  ·  readiness {ready['score']}%", "; ".join(ready["reasons"]) or "All high-impact details are settled.", *band_colour)

    if package:
        lo, likely, hi = package["cost"]
        pdf.card(f"Package chosen: {package['label']}", f"About {package['currency']} {likely:,} (range {lo:,} to {hi:,}), roughly {package['days']} working days. "
                 "Includes: " + ", ".join(package["items"]) + ".", BLUE, BLUE_BG)

    if brief["conflicts"]:
        pdf.heading("The client changed their mind", "Later message wins. Please confirm.", AMBER)
        for c in brief["conflicts"]:
            pdf.card(c["summary"], f"Before: “{c['older']['quote']}”   Now: “{c['newer']['quote']}”", AMBER, AMBER_BG)

    pdf.heading("In scope (confirmed)", "Build this. Each item shows the client's own words.", GREEN)
    for number, item in enumerate(confirmed, 1):
        quote = f"Client said: “{item['quote']}”" if item["kind"] != "answer" else f"Answer given: “{item['quote']}”"
        pdf.card(f"{number}. {item['text']}", f"{quote}   ({_source_note(item)})", GREEN, GREEN_BG)
    if not confirmed:
        pdf.card("Nothing confirmed yet", "", GREEN, GREEN_BG)

    if excluded:
        pdf.heading("Not included (the client said no)", "Do not build these.", SLATE)
        for item in excluded:
            pdf.card(item["text"], f"Client said: “{item['quote']}”", SLATE, SLATE_BG)

    if assumed:
        pdf.heading("Assumptions", "Only approved assumptions are part of the scope.", AMBER)
        for item in assumed:
            state = (item.get("decision") or {}).get("state")
            mark = {"approved": "Approved: ", "rejected": "NOT RIGHT: "}.get(state, "")
            pdf.checkbox_row(mark + item["text"], ticked=state == "approved")

    if missing:
        pdf.heading("Open questions", "Sorted by effect on cost and timeline. Not agreed yet.", RED)
        for item in missing:
            tag, colour, fill = level(item["priority"])
            detail = item["question"] + ("   [" + item["note"] + "]" if item["note"] else "")
            pdf.card(item["label"], detail, colour, fill, tag)
            pdf.room(8)
            pdf.set_draw_color(*LINE)
            pdf.line(LEFT, pdf.get_y() + 4, LEFT + WIDTH, pdf.get_y() + 4)
            pdf.ln(7)

    pdf.heading("Definition of done", "Acceptance checklist for handover.", BLUE)
    for row in brief["done"]:
        pdf.checkbox_row(row["text"])

    pdf.heading("Original client messages", "The source for everything above.", GREY)
    for number, message in enumerate(brief["messages"], 1):
        pdf.room(15)
        origin = {"voice": " (transcribed from a voice note)", "screenshot": " (transcribed from a screenshot)"}.get(
            (brief.get("sources") or [])[number - 1] if number <= len(brief.get("sources") or []) else "", "")
        pdf.write_at(LEFT, pdf.get_y(), WIDTH, f"Message {number}{origin}", 8.5, True, GREY)
        pdf.style(9.5)
        pdf.set_x(LEFT)
        pdf.multi_cell(WIDTH, 5, message, align="L")
        pdf.ln(3)

    pdf.room(55)
    pdf.heading("Sign-off", "Both sides agree this brief describes the project.", NAVY)
    if signoff:
        pdf.card(f"Approved online by {signoff['name']}",
                 f"{signoff['at'].replace('T', ' ')} UTC · version {signoff['version']}", GREEN, GREEN_BG)
        pdf.style(8, False, GREY)
        pdf.set_x(LEFT)
        pdf.multi_cell(WIDTH, 4.2, f"Fingerprint (SHA-256): {signoff['fingerprint']}\n"
                       f"Check it at: {base_url}/?v={signoff['fingerprint']}\n"
                       f"Agent log fingerprint at signing: {signoff.get('trace_head', '')[:32]}\n"
                       "Anything not listed as in scope or approved is not part of this agreement. "
                       "This is a tamper-evident receipt, not a legal e-signature.", align="L")
    else:
        y = pdf.get_y() + 12
        pdf.set_draw_color(*INK)
        for x, who in ((LEFT, "Client"), (LEFT + 95, "Developer")):
            pdf.line(x, y, x + 85, y)
            pdf.write_at(x, y + 2, 85, f"{who} name, signature and date", 8.5, colour=GREY)

    return bytes(pdf.output())
