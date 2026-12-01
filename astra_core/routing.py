"""Semantic routing policy. No input-length shortcut and no external classifier call."""
import re

ALIASES = {"HYBRID": "AUTO", "CLOUD_PREFERRED": "GPT_ONLY"}
MODES = ("AUTO", "LOCAL_ONLY", "GPT_ONLY", *ALIASES)
COMPLEX = (
    r"\b(debug|traceback|stack trace|race condition|deadlock|segfault|refactor)\b",
    r"\b(compare|trade.?offs?|technical approaches|architecture|design a system)\b",
    r"\b(multi.step|detailed plan|troubleshoot|root cause|prove|derive)\b",
    r"\b(programming|write (?:a |an )?(?:program|script|function)|code review)\b",
)
FOLLOWUP = re.compile(r"\b(?:more detail|explain (?:that|it)|what about|why is that|continue|elaborate|summarize our)\b", re.I)


def canonical_mode(mode):
    return ALIASES.get(mode, mode)


def complexity(text, context=(), patterns=COMPLEX):
    source = text
    if FOLLOWUP.search(text):
        source += " " + " ".join(message.get("content", "") for message in context[-6:] if message.get("role") == "user")
    for pattern in patterns:
        if re.search(pattern, source, re.I):
            return "complex", "Request or follow-up requires configured advanced reasoning capability."
    if "summar" in source.casefold() and sum(len(item.get("content", "")) for item in context) > 4500:
        return "complex", "The requested summary spans a larger context."
    return "basic", "Within configured local conversational capability."


def command_text(text):
    value = text.strip().rstrip('.!?').strip()
    return re.sub(r"^(?:hey\s+)?astra[,!:\s]+|^please\s+", "", value, flags=re.I).strip()
