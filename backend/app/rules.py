"""The rule engine: a second, independent reader that uses no AI at all.

It does three jobs:
  1. works when the AI is missing, busy or out of free quota (offline mode);
  2. cross-checks the AI: when both find the same thing, the brief says "2 checks";
  3. decides budget and launch date by plain code, because "20k" or "before the sale" is
     NOT a full answer, and an AI is too eager to call it one.
"""
import re
from datetime import date

from .verify import evidence_at, exact_words, read_context

# ============================ 1. keyword rules ==========================================
_LOGO = r"(?:logo|photos?|pictures?|images?|content|text|menu|branding|brand)"
_PAGE = (r"(?:home|about(?: us)?|contact(?: us)?|menu|products?|services?|pricing|gallery|portfolio|blog|"
         r"faq|team|testimonials?|shop|events?)")
_STYLE = (r"(?:modern|clean|minimal(?:ist)?|simple|elegant|premium|luxur(?:y|ious)|colou?rful|professional|"
          r"playful|bold|classy|sleek|attractive|beautiful)")
_LANG = r"(?:english|hindi|marathi|gujarati|tamil|telugu|kannada|bengali|malayalam|punjabi|konkani|urdu)"

# (key, text, pattern, covers, partial, done_when)
_RULES = [
    ("pay_upi", "Payments by UPI", r"\b(?:upi|phone ?pe|google ?pay|gpay|paytm|bhim)\b", ["payments"], [],
     "A customer can pay by UPI"),
    ("pay_gateway", "Online payment gateway", r"\b(?:razorpay|stripe|paypal|payu|cashfree|ccavenue|instamojo|payment gateway)\b",
     ["payments"], [], "A test payment goes through the gateway"),
    ("pay_cod", "Cash on delivery", r"\b(?:cash on delivery|cod|cash payment|pay (?:in )?cash|pay on delivery)\b",
     ["payments"], [], "A customer can choose cash on delivery"),
    ("pay_card", "Card or net banking payments", r"\b(?:(?:credit|debit) cards?|cards? payments?|net ?banking)\b",
     ["payments"], [], "A customer can pay by card"),
    ("pay_online", "Online payments (methods not named)",
     r"\b(?:pay(?:ments?)? online|online pay(?:ments?)?|accept(?:ing)? pay(?:ments?)?|take pay(?:ments?)?|"
     r"collect(?:ing)? (?:pay(?:ments?)?|donations?|fees)|payments?)\b", [], ["payments"], ""),
    ("order_online", "Customers can order online",
     r"\b(?:order(?:ing|s)? (?:online|on (?:the )?(?:site|website|app))|online order(?:s|ing)?|online (?:store|shop|shopping)|"
     r"e-?commerce|shopping cart|add to cart|checkout)\b", ["features"], [], "A customer can place an order on the site"),
    ("booking", "Visitors can book",
     r"\b(?:book(?:ing)?s?|appointments?|reservations?|schedul(?:e|ing))\b", ["features"], [],
     "A visitor can make a booking"),
    ("enquiry", "Visitors can send an enquiry",
     r"\b(?:enquir(?:y|ies|e)|inquir(?:y|ies|e)|contact form|lead form|request a quote)\b", ["features"], [],
     "An enquiry reaches the owner"),
    ("registration", "Registration form",
     r"\b(?:registration(?: form)?|sign[- ]?up form|register online)\b", ["features"], [],
     "A visitor can register and the owner receives it"),
    ("whatsapp", "WhatsApp contact or ordering", r"\bwhats ?app\b", ["features", "integrations"], [],
     "The WhatsApp link opens the right chat"),
    ("login_method", "Sign-in method named",
     r"\b(?:google|email|phone|otp|password|facebook)[- ](?:log ?in|sign ?in)\b|\b(?:log ?in|sign ?in) with (?:google|email|phone|otp|password|facebook)\b",
     ["login"], [], "A user can sign in with the named method"),
    ("login", "Users sign in", r"\b(?:log ?in|sign ?in|sign-in|user accounts?)\b", [], ["login"], ""),
    ("gallery", "Photo gallery", r"\b(?:photo |image |video )?gallery\b", ["features"], [], "The gallery shows the agreed photos"),
    ("blog", "Blog", r"\bblog\b", ["features"], [], "The owner can publish a blog post"),
    ("reviews", "Reviews or testimonials", r"\b(?:reviews?|testimonials?)\b", ["features"], [], "Reviews are shown on the site"),
    ("newsletter", "Newsletter sign-up", r"\b(?:newsletter|mailing list)\b", ["features"], [], "A visitor can subscribe"),
    ("dashboard", "Dashboard or reports", r"\b(?:dashboard|admin panel|admin area|reports?|analytics)\b", ["features"], [],
     "The dashboard shows the agreed numbers"),
    ("reminders", "Reminders or notifications", r"\b(?:reminders?|notifications?|alerts?)\b", ["features"], [],
     "A reminder is sent at the agreed time"),
    ("landing_page", "A single landing page", r"\blanding page\b", ["pages"], [], "The page loads and shows the agreed content"),
    ("pages_list", "A list of pages",
     rf"\b{_PAGE}\b(?:\s*(?:,|and|&)\s*{_PAGE}\b){{2,}}", ["pages"], [], "Every listed page opens"),
    ("page_one", "A page is named", rf"\b{_PAGE}\s+page\b", [], ["pages"], ""),
    ("design", "Look and feel described", rf"\b{_STYLE}\b(?:\s*(?:,|and|&|\+|aur)\s*{_STYLE}\b)*", ["design"], [],
     "The client agrees the design matches the description"),
    ("design_ref", "Example site named",
     r"\b(?:like|similar to|same as|inspired by|style of)\s+(?-i:[A-Z][\w]+(?:\.com)?|\w+\.(?:com|in|co)\b)", ["design"], [],
     "The design follows the named example"),
    ("devices", "Phones or other devices mentioned",
     r"\b(?:mobile(?:[- ]friendly)?|phones?|smartphones?|android|iphone|ios|responsive|tablets?|desktops?|laptops?)\b",
     ["devices"], [], "It works on the devices named"),
    ("fulfilment", "Pickup or delivery mentioned",
     r"\b(?:pick ?-?up|home delivery|delivery|shipping|courier|take ?-?away|dine ?-?in|ship (?:across|all over)|deliver(?:ing)? (?:to|across|all over))\b",
     ["fulfilment"], [], "Orders can be received the agreed way"),
    ("content_have", "Client already has content",
     rf"\b(?:i|we)\s+(?:already\s+)?(?:have|got)\s+(?:a\s+|an\s+|our\s+|the\s+|my\s+|all\s+|lots of\s+|many\s+|plenty of\s+|a lot of\s+)?{_LOGO}\b"
     rf"(?:\s*(?:,|and|&)\s*(?:a\s+|an\s+|our\s+|the\s+|my\s+)?(?:{_LOGO}|domain|hosting)\b)*",
     ["content"], [], "The client's content is used as supplied"),
    ("content_send", "Client will supply content",
     rf"\b(?:i|we)(?:'ll| will)\s+(?:provide|send|share|give)\s+(?:you\s+)?(?:the\s+|all\s+|our\s+|my\s+)?{_LOGO}\b",
     ["content"], [], "The client's content is used as supplied"),
    ("content_dev", "Developer makes content",
     r"\b(?:you|u)\s+(?:can |will |should )?(?:make|design|create|write|prepare|take)\s+(?:the |my |our )?(?:logo|content|text|photos?|images?)\b",
     ["content"], [], "The developer's content is approved"),
    ("hosting_have", "Domain or hosting already owned",
     r"\b(?:(?:i|we)\s+(?:already\s+)?(?:have|own|got)\b[^.!?\n]{0,40}\b(?:domain|hosting|web ?host)|(?:domain|hosting)\s+(?:is\s+)?(?:ready|done|bought|purchased))\b",
     ["hosting"], [], "The site is live on the client's domain"),
    ("hosting_any", "Domain or hosting mentioned", r"\b(?:domain|hosting|godaddy|hostinger|bigrock|namecheap)\b", [], ["hosting"], ""),
    ("maintenance", "Client will update the site",
     r"\b(?:i|we)\s+(?:will|'ll|can|want to|need to)\s+(?:update|edit|manage|change)\b|\b(?:easy|able)\s+to\s+(?:update|edit|manage|change)\b|"
     r"\b(?:update|edit|manage|change)\s+(?:it|the site|prices|menu|content|photos|products)\s+(?:myself|ourselves)\b|\badmin panel\b|\bcms\b",
     ["maintenance"], [], "The person updating the site has been shown how"),
    ("approval", "Client will check the work",
     r"\b(?:i|we)(?:'ll| will)\s+(?:check|review|test|approve|verify)\b|\bsign ?off\b|\bapproval\b", ["approval"], [],
     "The client has checked and approved"),
    ("users", "Types of users mentioned",
     r"\b(?:students?|teachers?|staff|admins?|patients?|doctors?|riders?|drivers?|members?|parents?|employees?|managers?|"
     r"residents?|volunteers?|donors?|tenants?|customers?)\b", [], ["users"], ""),
    ("integrations", "Connects to another tool",
     r"\b(?:integrat(?:e|ion|ed)|connect(?:ed)?|sync(?:ed)?)\s+(?:it\s+)?(?:with|to)\s+[^.,;!?\n]{2,40}", ["integrations"], [],
     "The connection works end to end"),
    ("data", "Privacy mentioned", r"\b(?:private|confidential|privacy|sensitive|encrypted)\b", [], ["data"], ""),
    ("language", "Site language named",
     rf"\b(?:(?:site|website|app|text|content|pages?)\s+(?:in|should be in)\s+|in\s+){_LANG}\b(?:\s*(?:,|and|&|\+)\s*{_LANG}\b)*",
     ["language"], [], "The text is in the agreed language"),
]
RULES = [(k, t, re.compile(p, re.I), c, pa, d) for k, t, p, c, pa, d in _RULES]

_WHAT = (r"website|web site|site|web ?app|web application|app|portfolio|landing page|dashboard|online store|"
         r"e-?commerce (?:site|store|website)|webpage|web page")
GOAL = re.compile(
    rf"\b(?:needs?|wants?|requires?|looking for|looking to (?:build|make|get)|build|make|create|develop|design|get)\b\s+"
    rf"(?:me\s+)?(?:a|an|my|our|the|one)?\s*(?:[\w-]+\s+){{0,3}}?(?P<what>{_WHAT})\b"
    r"(?P<tail>\s+(?:for|of|to|where)\s+[^.,;!?\n]{3,60})?", re.I)
_POSS = r"(?:apni|apne|meri|mere|mera|hamari|hamare|humari|humare)"
GOAL_HI = re.compile(
    rf"\b(?:(?P<pre>{_POSS}\s+[\w ]{{2,30}}?\s+ke liye)\s+(?:ek\s+)?)?(?P<what>{_WHAT})\s+(?:chahiye|banwani hai|banani hai|banana hai)\b"
    r"(?P<tail>\s+for\s+[^.,;!?\n]{3,60})?", re.I)


# rules whose label is vague on its own: show the client's words next to it
WITH_QUOTE = {"design", "design_ref", "devices", "fulfilment", "language", "users", "integrations", "page_one",
              "pages_list", "content_have", "content_send", "content_dev", "hosting_have", "hosting_any", "maintenance",
              "approval", "login", "data", "pay_online"}


def _unique_messages_hits(pattern, text, limit=1):
    for count, match in enumerate(pattern.finditer(text)):
        if count >= limit:
            break
        yield match


def keyword_hits(messages, allowed_ids):
    """One candidate per rule per message. Candidates are dicts ready for verify.sort_requirements."""
    out = []
    for number, text in enumerate(messages):
        seen = set()
        for pattern in (GOAL, GOAL_HI):
            for m in _unique_messages_hits(pattern, text):
                parts = m.groupdict()
                what, tail, pre = m.group("what").lower(), (parts.get("tail") or "").strip(), (parts.get("pre") or "").strip()
                out.append({
                    "text": f"A {what}" + (f" {tail}" if tail else f" ({pre})" if pre else ""),
                    "quote": m.group(0), "at": (number, m.start(), m.end()),
                    "covers": ["goal"] if (tail or pre) else [], "partial": [],
                    "done_when": f"The {what} is live and does what the client described",
                    "polarity": "auto", "rule": "goal"
                })
        for key, label, pattern, covers, partial, done in RULES:
            if not ({*covers, *partial} & allowed_ids):
                continue
            for m in _unique_messages_hits(pattern, text):
                if (key, m.start()) in seen:
                    continue
                seen.add((key, m.start()))
                shown = f"{label}: {m.group(0).strip()}" if key in WITH_QUOTE else label
                out.append({
                    "text": shown, "quote": m.group(0), "at": (number, m.start(), m.end()),
                    "covers": [c for c in covers if c in allowed_ids],
                    "partial": [c for c in partial if c in allowed_ids],
                    "done_when": done, "polarity": "auto", "rule": key,
                })
    return out


# ============================ 2. budget and launch date ==================================
MONTHS = {m: i for i, names in enumerate(
    [("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"), ("may",), ("jun", "june"),
     ("jul", "july"), ("aug", "august"), ("sep", "sept", "september"), ("oct", "october"), ("nov", "november"),
     ("dec", "december")], 1) for m in names}
_MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
MAGNITUDE = {"k": 1e3, "thousand": 1e3, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5,
             "crore": 1e7, "crores": 1e7, "cr": 1e7, "million": 1e6}
CURRENCY = {"₹": "INR", "rs": "INR", "inr": "INR", "rupee": "INR", "rupees": "INR", "$": "USD", "usd": "USD",
            "dollar": "USD", "dollars": "USD", "bucks": "USD", "€": "EUR", "eur": "EUR", "euro": "EUR",
            "euros": "EUR", "£": "GBP", "gbp": "GBP", "pound": "GBP", "pounds": "GBP"}

MONEY = re.compile(
    r"(?P<pre>₹|\brs\.?|\binr\b|\busd\b|\$|€|£|\beur\b|\bgbp\b)?\s*"
    r"(?P<num>\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)\s*"
    r"(?P<mag>k\b|thousand\b|lakhs?\b|lacs?\b|crores?\b|cr\b|million\b)?\s*"
    r"(?P<post>rupees?\b|rs\b\.?|inr\b|usd\b|dollars?\b|euros?\b|eur\b|gbp\b|pounds?\b|bucks\b)?", re.I)
BUDGET_WORDS = re.compile(
    r"\b(?:budget|cost|price|spend|pay|afford|around|about|upto|up to|under|within|max(?:imum)?|approx\w*|charges?|"
    r"fees?|quote|investment|roughly|nearly)\b", re.I)
NOT_MONEY_NEXT = re.compile(
    r"^\s*(?:students?|people|users?|customers?|items?|products?|pages?|days?|weeks?|months?|years?|hours?|minutes?|mins?|"
    r"photos?|images?|members?|clients?|riders?|orders?|employees?|staff|rooms?|tables?|seats?|%|percent|km|kg|gb|mb|"
    rf"{_MONTH})\b", re.I)
APPROX = re.compile(r"\b(?:around|about|approx\w*|roughly|nearly|almost)\b|~", re.I)
BUDGET_VAGUE = re.compile(
    r"\bbudget\b[^.!?\n]{0,25}\b(?:not (?:decided|fixed|finali[sz]ed|sure)|undecided|tbd|flexible|open|no idea|depends)\b|"
    r"\b(?:no|low|tight|small|limited)\s+budget\b|\bbudget (?:nahi|abhi decide nahi)", re.I)


def _amount_text(value, currency):
    shown = f"{value:,.0f}"
    return shown + (f" {currency}" if currency else "")


def find_budget(messages):
    found = []
    for number, text in enumerate(messages):
        for m in MONEY.finditer(text):
            digits = m.group("num")
            has_cur = bool(m.group("pre") or m.group("post"))
            mag = (m.group("mag") or "").lower()
            before = text[max(0, m.start() - 35) : m.start()]
            context = bool(BUDGET_WORDS.search(before))
            if not (has_cur or context):
                continue
            if not has_cur and NOT_MONEY_NEXT.match(text[m.end() :]):
                continue
            value = float(digits.replace(",", "")) * MAGNITUDE.get(mag, 1)
            if value < 100 and not has_cur:
                continue
            if len(digits.replace(",", "")) >= 9 and not has_cur:
                continue
            cur = CURRENCY.get((m.group("pre") or m.group("post") or "").lower().strip("."), None)
            start = m.start() + (len(m.group(0)) - len(m.group(0).lstrip()))
            end = m.start() + len(m.group(0).rstrip())
            lead = re.split(r"[.!?\n]", text[max(0, start - 35) : start])[-1]  # include "Budget is around ..."
            word = BUDGET_WORDS.search(lead)
            if word:
                start -= len(lead) - word.start()
            found.append({"kind": "amount", "message": number, "start": start, "end": end, "amount": value,
                          "currency": cur, "approx": bool(APPROX.search(before[-20:]))})
        for m in BUDGET_VAGUE.finditer(text):
            found.append({"kind": "vague", "message": number, "start": m.start(), "end": m.end()})
    return found


_EVENT = (r"sale|launch|festival|fest|event|diwali|holi|eid|christmas|wedding|opening|anniversary|season|exam|"
          r"semester|new year|expo|mela|campaign|puja|navratri|onam|pongal|ganesh chaturthi|rakhi|valentine\w*|"
          r"black friday|party|function|ceremony|conference|workshop|seminar|concert|match")
DATE_DMY = re.compile(rf"\b(?P<d>[0-3]?\d)(?:st|nd|rd|th)?\s*(?:of\s+)?(?P<m>{_MONTH})\b\.?(?:\s*,?\s*(?P<y>20\d{{2}}))?", re.I)
DATE_MDY = re.compile(rf"\b(?P<m>{_MONTH})\.?\s+(?P<d>[0-3]?\d)(?:st|nd|rd|th)?\b(?:\s*,?\s*(?P<y>20\d{{2}}))?", re.I)
DATE_NUM = re.compile(r"\b(?P<d>[0-3]?\d)[/\-.](?P<m>[01]?\d)[/\-.](?P<y>20\d{2}|\d{2})\b")
DEADLINE_CUE = re.compile(
    r"\b(?:by|before|until|till|live|launch(?:ed)?|ready|deliver(?:ed|y)?|deadline|due|need it|go live|finish(?:ed)?|"
    r"complete(?:d)?|latest|start)\b", re.I)
DEADLINE_AFTER = re.compile(r"^\W{0,3}(?:tak|se pehle|ke andar|is the deadline|deadline|at the latest|latest)\b", re.I)
EVENT_NEAR = re.compile(rf"\b(?:{_EVENT})\b[^.!?\n]{{0,25}}$", re.I)
EVENT_PHRASE = re.compile(
    rf"\b(?:before|by|till|until|ahead of|prior to)\s+(?:my|our|the|your)?\s*(?:[\w']+\s+){{0,3}}?(?P<event>{_EVENT})\b(?:\s+(?P<event2>{_EVENT})\b)?", re.I)
URGENT = re.compile(r"\b(?:asap|urgent(?:ly)?|immediately|as soon as possible|right away|jaldi|turant|soon|quickly)\b", re.I)
EVENT_PHRASE_HI = re.compile(rf"\b(?:[\w']+\s+){{0,2}}?(?P<event>{_EVENT})\s+(?:se pehle|tak)\b", re.I)
RELATIVE = re.compile(
    r"\b(?:(?:in|within|after)\s+(?:a|an|\d+|one|two|three|four|five|six|seven|ten|twelve)\s+(?:day|week|month)s?|tomorrow|"
    r"next\s+(?:week|month)|this\s+(?:week|month|weekend)|end of (?:the )?(?:month|week|year))\b", re.I)
EVENT_GROUP = {"anniversary": "sale", "festival": "fest"}


def _valid_date(day, month):
    try:
        date(2024, month, day)
        return True
    except ValueError:
        return False


def find_deadline(messages):
    found = []
    for number, text in enumerate(messages):
        spans = []
        for pattern in (DATE_DMY, DATE_MDY, DATE_NUM):
            for m in pattern.finditer(text):
                raw_month = m.group("m")
                month = int(raw_month) if raw_month.isdigit() else MONTHS[raw_month.lower().rstrip(".")]
                day = int(m.group("d"))
                if not (1 <= month <= 12 and _valid_date(day, month)):
                    continue
                if any(s <= m.start() < e for s, e in spans):
                    continue
                end = m.end() - 1 if text[m.end() - 1] == "." else m.end()
                spans.append((m.start(), end))
                before = text[max(0, m.start() - 40) : m.start()]
                cue = bool(DEADLINE_CUE.search(before) or DEADLINE_AFTER.match(text[m.end() : m.end() + 25]))
                event_noun = EVENT_NEAR.search(before)
                if cue and not (event_noun and not re.search(r"\b(?:by|before|until|till)\s*$", before.strip() + " ", re.I)):
                    kind = "date"
                elif event_noun:
                    kind = "event_date"
                else:
                    kind = "date_plain"
                noun = EVENT_GROUP.get(event_noun.group(0).split()[0].lower(), event_noun.group(0).split()[0].lower()) if event_noun else None
                found.append({"kind": kind, "message": number, "start": m.start(), "end": end, "day": day,
                              "month": month, "event": noun})
        for m in EVENT_PHRASE.finditer(text):
            ev = (m.group("event2") or m.group("event")).lower()
            found.append({"kind": "event", "message": number, "start": m.start(), "end": m.end(),
                          "event": EVENT_GROUP.get(ev, ev)})
        for m in EVENT_PHRASE_HI.finditer(text):
            ev = m.group("event").lower()
            found.append({"kind": "event", "message": number, "start": m.start(), "end": m.end(), "event": EVENT_GROUP.get(ev, ev)})
        for m in RELATIVE.finditer(text):
            found.append({"kind": "relative", "message": number, "start": m.start(), "end": m.end()})
        for m in URGENT.finditer(text):
            found.append({"kind": "urgent", "message": number, "start": m.start(), "end": m.end()})
    return found


def _ref(e, quote):
    return {"message": e["message"], "start": e["start"], "end": e["end"], "quote": quote}


def resolve(messages):
    """Turn the raw finds into a status for budget and deadline. Returns (status_by_id, conflicts, items).

    status: {"state": "answered"|"partial"|"missing", "note": key, "quote": client's words}
    items:  confirmed/assumed lines to show on screen, each with exact offsets.
    """
    status, conflicts, items = {}, [], []

    def span(e):
        return messages[e["message"]][e["start"] : e["end"]]

    def line(e, text, covers_id):
        ev = evidence_at(messages, e["message"], e["start"], e["end"])
        ctx = read_context(messages, ev)
        return {"text": text, "quote": exact_words(messages, ev), "evidence": ev, "sentence": ctx["sentence"],
                "covers": [], "partial": [], "done_when": "", "polarity": "include", "source": ["rules"],
                "kind": "confirmed", "entity": covers_id}, ctx

    # ---- budget ----
    budget = find_budget(messages)
    amounts, good = [], []
    for e in budget:
        if e["kind"] != "amount":
            continue
        ev = evidence_at(messages, e["message"], e["start"], e["end"])
        ctx = read_context(messages, ev)
        (amounts if (ctx["hedged"] or ctx["deferred"]) else good).append(e)
    vague = [e for e in budget if e["kind"] == "vague"]
    if good:
        latest = good[-1]
        for older in good[:-1]:
            same_money = older["amount"] == latest["amount"] and (older["currency"] == latest["currency"] or None in (older["currency"], latest["currency"]))
            if older["message"] != latest["message"] and not same_money:
                conflicts.append({"kind": "budget", "older": _ref(older, span(older)), "newer": _ref(latest, span(latest)),
                                  "summary": f"Budget changed from {span(older)} to {span(latest)}. Using the later one."})
        cur = latest["currency"]
        shown = ("about " if latest["approx"] else "") + _amount_text(latest["amount"], cur)
        text = f"Budget of {shown}" + ("" if cur else " (currency not stated)")
        item, _ = line(latest, text, "budget")
        item["value"] = {"amount": latest["amount"], "currency": cur, "approx": latest["approx"]}
        item["done_when"] = "The work is delivered within the agreed budget"
        items.append(item)
        status["budget"] = ({"state": "answered", "quote": item["quote"]} if cur
                            else {"state": "partial", "note": "no_currency", "quote": item["quote"]})
    elif amounts or vague:
        e = (amounts or vague)[-1]
        status["budget"] = {"state": "partial", "note": "vague", "quote": span(e)}
        if vague and not amounts:
            item, _ = line(vague[-1], "Budget not fixed yet", "budget")
            items.append(item)
    # ---- deadline ----
    found = find_deadline(messages)
    dates = [e for e in found if e["kind"] == "date"]
    events = [e for e in found if e["kind"] == "event"]
    event_dates = [e for e in found if e["kind"] == "event_date"]
    if dates:
        latest = dates[-1]
        for older in dates[:-1]:
            if older["message"] != latest["message"] and (older["day"], older["month"]) != (latest["day"], latest["month"]):
                conflicts.append({"kind": "deadline", "older": _ref(older, span(older)), "newer": _ref(latest, span(latest)),
                                  "summary": f"Launch date changed from {span(older)} to {span(latest)}. Using the later one."})
        item, _ = line(latest, f"Live by {span(latest)}", "deadline")
        item["done_when"] = f"The site is live on or before {span(latest)}"
        items.append(item)
        status["deadline"] = {"state": "answered", "quote": span(latest)}
    else:
        paired = None
        for ev in events:
            for d in event_dates:
                if ev["event"] == d["event"] or (len(events) == 1 and len(event_dates) == 1):
                    paired = (ev, d)
        if paired:
            ev, d = paired
            item, _ = line(ev, f"Live before the {ev['event']} on {span(d)}", "deadline")
            item["done_when"] = f"The site is live before {span(d)}"
            items.append(item)
            status["deadline"] = {"state": "answered", "quote": f"{span(ev)} … {span(d)}"}
        else:
            for kind, note, label in (("event", "event", "Live before an event (no date given)"),
                                       ("event_date", "event_date", "An event date is mentioned (launch date unclear)"),
                                       ("date_plain", "unclear_date", "A date is mentioned (unclear if it is the launch date)"),
                                       ("relative", "relative", "Wants it within a time frame (no calendar date)"),
                                       ("urgent", "urgent", "Wants it quickly (no date given)")):
                hits = [e for e in found if e["kind"] == kind]
                if hits:
                    e = hits[-1]
                    item, _ = line(e, label, "deadline")
                    items.append(item)
                    status["deadline"] = {"state": "partial", "note": note, "quote": span(e)}
                    break
    return status, conflicts, items


def looks_hinglish(messages) -> bool:
    words = re.compile(
        r"\b(?:chahiye|chahie|nahi|nahin|nhi|hai|hain|mein|mera|mere|meri|kya|aur|karna|karne|bhi|hoga|wala|wale|kaise|"
        r"kitna|kitni|lekin|abhi|jaldi|bas|banwani|banani)\b|[\u0900-\u097F]", re.I)
    return sum(len(words.findall(m)) for m in messages) >= 2
