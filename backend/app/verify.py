"""Step 3: plain code (not AI) proves every quote exists, then reads the sentence for traps.

Nothing reaches Confirmed unless ALL of these are true:
  1. the quote is found, word for word, inside the client's own messages;
  2. the sentence does not sound unsure ("maybe", "not decided", "shayad");
  3. the sentence does not postpone it ("later", "phase 2", "baad mein");
  4. the AI and this file agree on whether the client said YES or NO to it.

Every result carries character offsets, so the screen can highlight the exact words.
"""
import re

CURLY = {"‘": "'", "’": "'", "“": '"', "”": '"', "\u00a0": " "}

# --- word lists (English + common Hinglish) -------------------------------------------
NEG = re.compile(
    r"\b(?:no|not|never|without|nothing|none|neither|nor|cannot|can't|cant|don't|dont|doesn't|"
    r"doesnt|won't|wont|isn't|isnt|aren't|arent|skip|avoid|exclude|excluding|"
    r"nahi|nahin|nhi|mat|bina)\b"
)
POST_NEG = re.compile(
    r"^\W*(?:(?:is|are|was|were|will be|would be) )?(?:not (?:needed|required|necessary|wanted|now)|"
    r"no need|isn't needed|aren't needed|nahi chahiye|nahin chahiye|nhi chahiye|can wait)\b"
)
NOT_A_NEGATION = re.compile(r"\b(?:no later than|not later than|not only|not just|no matter|nothing but|no doubt)\b")
HEDGE = re.compile(
    r"\b(?:maybe|might|perhaps|possibly|not sure|probably|thinking about|if possible|unsure|undecided|"
    r"not decided|haven't decided|have not decided|tbd|to be decided|not finali[sz]ed|no idea|don't know|"
    r"nice to have|optional|if budget allows|if time permits|depends|"
    r"shayad|pata nahi|dekhte hain|soch raha|soch rahi|soch rahe|ho sake to|agar possible)\b"
)
DEFER = re.compile(
    r"\b(?:later|baad mein|baad me|phase (?:2|two)|next phase|in (?:the )?future|eventually|someday|"
    r"down the line|not now|for now no|second version|v2)\b"
)
CLAUSE_SPLIT = re.compile(r"[,;:()]|\s[–—-]\s|\b(?:but|however|though|although|lekin|magar)\b")
SENTENCE_END = re.compile(r"[.!?]+(?=\s|$)|\n")


# --- text folding with an offset map --------------------------------------------------
def fold(text: str):
    """Lower-case, straighten curly quotes, collapse spaces. Returns (folded, map to original index)."""
    chars, index, last_space = [], [], True
    for i, ch in enumerate(text):
        ch = CURLY.get(ch, ch)
        if ch.isspace():
            if not last_space:
                chars.append(" ")
                index.append(i)
            last_space = True
            continue
        last_space = False
        for low in ch.lower():
            chars.append(low)
            index.append(i)
    if chars and chars[-1] == " ":
        chars.pop()
        index.pop()
    return "".join(chars), index


def normalise(text: str) -> str:
    return fold(text)[0]


def _sentence_bounds(text: str, start: int, end: int):
    left = 0
    for m in SENTENCE_END.finditer(text, 0, start):
        left = m.end()
    m = SENTENCE_END.search(text, end)
    return left, (m.end() if m else len(text))


def evidence_at(messages, number, start, end):
    s0, s1 = _sentence_bounds(messages[number], start, end)
    return {"message": number, "start": start, "end": end, "s_start": s0, "s_end": s1}


def _pattern(quote):
    wanted = normalise(quote or "").strip(" .,!?\"'")
    if len(wanted) < 2:
        return None
    # whole words only: "app" is not in "happy", and "don" is not in "don't" or "shop's"
    return re.compile(r"(?<!\w)(?<!\w')" + re.escape(wanted) + r"(?!\w|'\w)")


def find_all(quote: str, messages: list[str]):
    """Every place the words appear in the LATEST message that contains them (latest message wins)."""
    pattern = _pattern(quote)
    if not pattern:
        return []
    for number in range(len(messages) - 1, -1, -1):
        folded, index = fold(messages[number])
        found = [evidence_at(messages, number, index[m.start()], index[m.end() - 1] + 1)
                 for m in pattern.finditer(folded)]
        if found:
            return found
    return []


def find_quote(quote: str, messages: list[str]):
    """The first place the words appear, as character offsets, or None if they are not there."""
    found = find_all(quote, messages)
    return found[0] if found else None


def read_context(messages, ev) -> dict:
    """Read the sentence around the quote: is it a no, unsure, or postponed?"""

    def clean(t):
        t = t.lower().replace("’", "'").replace("‘", "'")
        return NOT_A_NEGATION.sub(" ", t)

    text = messages[ev["message"]]
    sentence = clean(text[ev["s_start"] : ev["s_end"]])
    pre = CLAUSE_SPLIT.split(clean(text[ev["s_start"] : ev["start"]]))[-1]
    inside = clean(text[ev["start"] : ev["end"]])
    post = CLAUSE_SPLIT.split(clean(text[ev["end"] : ev["s_end"]]))[0]
    negated = bool(
        NEG.search(" ".join(pre.split()[-5:]))
        or NEG.search(inside)
        or POST_NEG.search(" ".join(post.split()[:6]))
    )
    return {
        "sentence": text[ev["s_start"] : ev["s_end"]].strip(),
        "negated": negated,
        "hedged": bool(HEDGE.search(sentence)),
        "deferred": bool(DEFER.search(sentence)),
    }


# --- the gate -------------------------------------------------------------------------
def _verdict(ev, polarity, messages):
    ctx = read_context(messages, ev)
    out = {"evidence": ev, "sentence": ctx["sentence"]}
    if ctx["hedged"]:
        return {**out, "bucket": "assumed", "kind": "hedged", "reason": "The client sounded unsure"}
    if ctx["deferred"]:
        return {**out, "bucket": "assumed", "kind": "deferred", "reason": "The client said this can wait until later"}
    if polarity == "auto":
        polarity = "exclude" if ctx["negated"] else "include"
    if polarity == "exclude" and ctx["negated"]:
        return {**out, "bucket": "excluded", "kind": "excluded", "reason": "The client said no to this"}
    if polarity == "exclude":
        return {**out, "bucket": "assumed", "kind": "disagree",
                "reason": "The AI read this as “not wanted”, but the client's words do not clearly say no"}
    if ctx["negated"]:
        return {**out, "bucket": "assumed", "kind": "negation",
                "reason": "There is a “no/not” next to these words. Check the client did not mean the opposite"}
    return {**out, "bucket": "confirmed", "kind": "confirmed", "reason": ""}


def judge(quote, polarity, messages, at=None):
    """Decide where one claim goes. Returns a dict with bucket, kind, reason, evidence, sentence.

    bucket: confirmed | excluded | assumed.  polarity "auto" means a rule (code) made the claim,
    so code agrees with itself about yes/no. If the words appear more than once, EVERY occurrence is
    read and the most cautious reading wins.
    """
    places = [evidence_at(messages, *at)] if at else find_all(quote, messages)
    if not places:
        return {"bucket": "assumed", "kind": "ungrounded", "evidence": None, "sentence": "",
                "reason": "No matching words found in the client's messages"}
    verdicts = [_verdict(ev, polarity, messages) for ev in places]
    flagged = next((v for v in verdicts if v["bucket"] == "assumed"), None)
    if flagged:
        return flagged
    if len({v["bucket"] for v in verdicts}) > 1:
        return {**verdicts[0], "bucket": "assumed", "kind": "mixed",
                "reason": "These words appear more than once with different meanings. Check which one counts"}
    return verdicts[0]


def exact_words(messages, ev) -> str:
    """The quote shown to people is always sliced from the client's message by code, never typed by the AI."""
    return messages[ev["message"]][ev["start"] : ev["end"]]


def sort_requirements(requirements, messages, source="ai"):
    """Split claims into (confirmed, excluded, assumed). `requirements` are Requirement objects or dicts."""
    confirmed, excluded, assumed = [], [], []
    for req in requirements:
        item = req.model_dump() if hasattr(req, "model_dump") else dict(req)
        verdict = judge(item.get("quote", ""), item.get("polarity", "include"), messages, item.pop("at", None))
        item["source"] = [source]
        item["kind"] = verdict["kind"]
        if verdict["evidence"]:
            item.update(evidence=verdict["evidence"], quote=exact_words(messages, verdict["evidence"]),
                        sentence=verdict["sentence"])
        else:
            item.update(claimed_quote=item.get("quote", ""), quote="", evidence=None, sentence="")
        if verdict["bucket"] == "assumed":
            item.update(covers=[], partial=[], reason=verdict["reason"])
        elif verdict["bucket"] == "excluded":
            if source == "rules":
                item["text"] = f"Not wanted: {item['quote']}"
            item["covers"] = sorted(set(item["covers"]) | set(item.get("partial", [])))
            item["partial"] = []
        {"confirmed": confirmed, "excluded": excluded, "assumed": assumed}[verdict["bucket"]].append(item)
    return confirmed, excluded, assumed


def looks_like_injection(messages) -> bool:
    """A friendly warning only. The design is safe either way, because only verified quotes pass."""
    pattern = re.compile(
        r"ignore (?:all |any )?(?:the )?(?:previous|above|prior) (?:instructions|rules)|system prompt|"
        r"you are now|mark (?:every|all|everything)|disregard (?:the )?(?:rules|instructions)|as an ai"
    )
    return any(pattern.search(normalise(m)) for m in messages)
