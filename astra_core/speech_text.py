"""Clean assistant output without translating decorative symbols into speech."""
import re

REACTIONS = re.compile(
    r"(?<!\w)\[?[#*0-9]\ufe0f?\u20e3\]?|"
    r"[\U0001f000-\U0001faff\u2600-\u26ff\u2700-\u27bf\u200d\ufe0e\ufe0f\U000e0020-\U000e007f]"
)
SHORTCODE = re.compile(r"(?<![\w:]):[a-zA-Z_][a-zA-Z0-9_+-]*:(?![\w:])")
ANNOTATIONS = re.compile(
    r"(?i)\[\s*(?:laughs?|laughing|chuckles?|giggles?|sighs?|smiles?|winks?|pauses?|emoji(?::[^\]\n]*)?)\s*\]"
)
THINK_BLOCK = re.compile(r"(?is)<think>.*?(?:</think>|$)")


def clean_response(text):
    return ANNOTATIONS.sub("", SHORTCODE.sub("", REACTIONS.sub("", THINK_BLOCK.sub("", text)))).strip()

# Cut common afterthoughts only when a complete answer already precedes them.
AFTERTHOUGHT = re.compile(
    r"(?im)(?<=[.!?])\s+(?=\(\s*(?:or|though|but|also|of course)\b)"
)
OFFER = re.compile(
    r"(?im)(?<=[.!?])\s+(?=(?:would you like (?:me|another)|"
    r"let me know if (?:you|there)|is there anything else)\b)"
)
JOKE_LABEL = re.compile(r"(?im)^\s*(?:another\s+)?joke(?:\s+\d+)?\s*:")
JOKE_REQUEST = re.compile(r"\bjokes?\b", re.I)
ENDEARMENT = re.compile(r"(?i),\s+(?:love|darling|sweetheart)(?=[.!?](?:\s|$))")


def spoken_reply(text, request):
    text = clean_response(text)
    text = AFTERTHOUGHT.split(text, maxsplit=1)[0].rstrip()
    text = OFFER.split(text, maxsplit=1)[0].rstrip()
    labels = list(JOKE_LABEL.finditer(text))
    if labels:
        if not JOKE_REQUEST.search(request) and labels[0].start():
            text = text[:labels[0].start()].rstrip()
        elif len(labels) > 1:
            text = text[:labels[1].start()].rstrip()
    return ENDEARMENT.sub("", text)


_WAKE_ALIAS = re.compile(
    r"^(?:ask\s+(?:astra|the)|as\s+star|a\s+star)(?:\s*[,.:!?-]+\s*|\s+|$)",
    re.I,
)
_WAKE_COMMAND = re.compile(
    r"^(?:what|when|why|where|who|how|which|are\s+you|tell\s+me|show\s+me|"
    r"can\s+you|could\s+you|explain|turn\s+(?:on|off))\b",
    re.I,
)
_WAKE_MATH_MISHEARD = re.compile(
    r"^(?:(?:astra|ask\s+(?:astra|the)|as\s+star|a\s+star)[,.:!?\s]+)?"
    r"(?:one|1)\s+is\s+((?:\d{1,6}|zero|one|two|three|four|five|six|seven|eight|nine|ten)"
    r"\s+(?:plus|minus|times|divided by)\s+"
    r"(?:\d{1,6}|zero|one|two|three|four|five|six|seven|eight|nine|ten))[.?!]*$",
    re.I,
)


def normalize_wake_prefix(text):
    """Canonicalize an ambiguous leading sound only inside a verified wake capture."""
    if math_question := _WAKE_MATH_MISHEARD.fullmatch(text.strip()):
        return f"ASTRA, What is {math_question[1]}?"
    alias = _WAKE_ALIAS.match(text)
    if alias:
        command = text[alias.end():].lstrip()
        if not command or _WAKE_COMMAND.match(command):
            return ("ASTRA, " + command) if command else "ASTRA"
    return text


def sentence_budget(request):
    # Detailed tasks and explicitly requested longer responses remain available.
    if re.search(r"\b(?:details?|detailed|thoroughly|elaborate|in depth|step.by.step|steps|recipe|instructions|troubleshoot|plan|routine|story|long|list|compare|how (?:do|can|should|to))\b", request, re.I):
        return None
    return 3 if JOKE_REQUEST.search(request) else 2


def sentence_ends(text):
    # A title before a name is not a complete spoken sentence.
    return [m for m in re.finditer(r'[.!?](?=\s|$)', text)
            if not re.search(r'\b(?:mr|mrs|ms|dr|prof|sr|jr|st|e\.g|i\.e)\.$',text[:m.end()],re.I)]


def bounded_speech(text, request):
    budget = sentence_budget(request)
    ends = sentence_ends(text)
    return text[:ends[budget-1].end()] if budget and len(ends) >= budget else text


class SpokenStream:
    """Emit complete, cleaned speech incrementally without exposing think blocks."""
    def __init__(self, request, *, early_clause=False):
        self.request, self.raw, self.emitted = request, "", ""
        self.early_clause = early_clause
        self.complete = False

    def push(self, text, *, final=False):
        if self.complete:
            return ""
        self.raw += text
        cleaned = bounded_speech(spoken_reply(self.raw, self.request), self.request)
        budget = sentence_budget(self.request)
        ends = sentence_ends(cleaned)
        finished = bool(budget and len(ends) >= budget)
        if not cleaned.startswith(self.emitted):
            return ""
        limit = len(cleaned) if final else (ends[-1].end() if ends else 0)
        # Opt-in terminals can synthesize a substantial first clause while the
        # rest of the sentence is generated. Keep every character and existing
        # sanitization; never cut words, decimals or a tiny introductory phrase.
        if self.early_clause and not self.emitted and not final and not ends and not JOKE_REQUEST.search(self.request):
            for boundary in re.finditer(r'[,;:](?=\s|$)|\s[—–](?=\s|$)', cleaned):
                prefix = cleaned[:boundary.end()]
                if len(prefix) >= 40 and len(prefix.split()) >= 6:
                    limit = min(limit, boundary.end()) if limit else boundary.end()
                    break
        if limit <= len(self.emitted):
            return ""
        part = cleaned[len(self.emitted):limit]
        self.emitted = cleaned[:limit]
        self.complete = finished and limit == len(cleaned)
        return part
