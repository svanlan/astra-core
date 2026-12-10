"""Workstreams E & F: Contextual Visual Response Engine & Interactive Recipe Parser.

Provides:
- Validated structured VisualResponse envelopes (recipe, agenda, school_briefing, daily_briefing, checklist, summary)
- Saved-recipe-first lookup in Knowledge Center (preserving exact saved ingredients & quantities)
- Structured recipe parser (servings, prep/cook times, ingredients with scalable quantities, steps, notes)
- Voice cooking command helpers ("next step", "previous step", "repeat step", "double the recipe")
"""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any
from uuid import uuid4

SCHEMA_VERSION = 1
ALLOWED_VISUAL_TYPES = {"recipe", "agenda", "school_briefing", "daily_briefing", "checklist", "summary"}

RECIPE_QUERY_RE = re.compile(
    r"(?:show\s+me|pull\s+up|open|find|what(?:'s|\s+is)|display)\s+(?:my\s+|our\s+|the\s+)?(?:saved\s+)?([a-z0-9 '&-]{2,60}?)\s+recipe\b|"
    r"\brecipe\s+for\s+([a-z0-9 '&-]{2,60})",
    re.I,
)

SAVED_RECIPES_LIST_RE = re.compile(r"\b(?:show\s+me\s+my\s+saved\s+recipes|what\s+recipes\s+do\s+i\s+have)\b", re.I)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def build_visual_response(
    *,
    response_type: str,
    title: str,
    subtitle: str = "",
    content: dict[str, Any],
    source: str = "astra-core",
    freshness: str = "live",
    terminal_id: str = "",
    conversation_id: str = "",
    actions: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    if response_type not in ALLOWED_VISUAL_TYPES:
        raise ValueError(f"Unsupported visual response type: {response_type}")
    return {
        "schema_version": SCHEMA_VERSION,
        "id": f"vis_{uuid4().hex[:12]}",
        "type": response_type,
        "title": title[:140],
        "subtitle": subtitle[:220],
        "content": content,
        "source": source,
        "freshness": freshness,
        "terminal_id": terminal_id,
        "conversation_id": conversation_id,
        "timestamp": _now_iso(),
        "actions": actions or [],
    }


def parse_structured_recipe(title: str, raw_content: str, *, provenance: str = "saved_personal") -> dict[str, Any]:
    """Derives structured ingredients, steps, servings, and times from saved recipe text without modifying it."""
    lines = [ln.strip() for ln in (raw_content or "").splitlines() if ln.strip()]
    servings = None
    prep_time = ""
    cook_time = ""
    ingredients: list[dict[str, Any]] = []
    steps: list[str] = []
    notes: list[str] = []
    section = "auto"

    for ln in lines:
        low = ln.lower().rstrip(":")
        if re.match(r"^(?:#+\s*)?ingredients?$", low):
            section = "ingredients"
            continue
        if re.match(r"^(?:#+\s*)?(?:instructions?|directions?|steps?|method)$", low):
            section = "steps"
            continue
        if re.match(r"^(?:#+\s*)?(?:notes?|tips?)$", low):
            section = "notes"
            continue
        m_srv = re.search(r"\bserv(?:es|ings)\s*[:=]?\s*(\d+)", ln, re.I)
        if m_srv and servings is None:
            servings = int(m_srv.group(1))
            continue
        m_prep = re.search(r"\bprep(?:\s+time)?\s*[:=]\s*([^,|]+)", ln, re.I)
        if m_prep:
            prep_time = m_prep.group(1).strip()
            continue
        m_cook = re.search(r"\bcook(?:\s+time)?\s*[:=]\s*([^,|]+)", ln, re.I)
        if m_cook:
            cook_time = m_cook.group(1).strip()
            continue

        clean_ln = re.sub(r"^[-*•]\s*", "", ln)
        if section == "ingredients" or (section == "auto" and re.match(r"^[-*•]\s+", ln)):
            # Parse leading numeric quantity if present (preserves exact original text)
            m_qty = re.match(r"^(\d+(?:\.\d+)?(?:/\d+)?)\s+(.*)$", clean_ln)
            qty = None
            rest = clean_ln
            if m_qty:
                raw_q = m_qty.group(1)
                rest = m_qty.group(2)
                try:
                    if "/" in raw_q:
                        n, d = raw_q.split("/", 1)
                        qty = round(float(n) / float(d), 3)
                    else:
                        qty = float(raw_q)
                except Exception:
                    qty = None
            ingredients.append({"text": clean_ln, "quantity": qty, "rest": rest, "checked": False})
        elif section == "steps" or (section == "auto" and re.match(r"^\d+[.)]\s+", ln)):
            steps.append(re.sub(r"^\d+[.)]\s*", "", clean_ln))
        elif section == "notes":
            notes.append(clean_ln)
        else:
            if not ingredients:
                notes.append(clean_ln)
            else:
                steps.append(clean_ln)

    missing = []
    if not ingredients:
        missing.append("ingredients list")
    if not steps:
        missing.append("step-by-step instructions")

    return {
        "title": title,
        "provenance": provenance,
        "servings": servings or 4,
        "servings_known": servings is not None,
        "prep_time": prep_time,
        "cook_time": cook_time,
        "ingredients": ingredients,
        "steps": steps,
        "notes": notes,
        "missing_fields": missing,
        "raw_text": raw_content[:6000],
    }


def try_saved_recipe_response(
    text: str,
    knowledge_store,
    *,
    profile: str = "family",
    terminal_id: str = "",
    conversation_id: str = "",
) -> tuple[str, dict[str, Any]] | None:
    """Checks if the user asked for a saved recipe and builds a concise spoken + native visual response."""
    if knowledge_store is None:
        return None
    clean = (text or "").strip()

    # 1. List all saved recipes
    if SAVED_RECIPES_LIST_RE.search(clean):
        recipes = [
            e for e in knowledge_store.list_entries(include_archived=False)
            if e.get("entry_type") == "recipe" or "recipe" in (e.get("category") or "").lower() or "recipe" in (e.get("tags") or "").lower()
        ]
        if not recipes:
            return ("You don't have any saved recipes in Knowledge Center yet. You can ask me to remember any recipe.", {})
        names = [r["title"] for r in recipes[:12]]
        vis = build_visual_response(
            response_type="checklist",
            title="Saved Recipes",
            subtitle=f"{len(recipes)} saved recipe(s) in Knowledge Center",
            content={"items": [{"title": r["title"], "detail": r["category"]} for r in recipes[:15]]},
            source="Knowledge Center",
            terminal_id=terminal_id,
            conversation_id=conversation_id,
        )
        return (f"You have {len(recipes)} saved recipe(s): {', '.join(names[:5])}.", vis)

    # 2. Specific recipe request
    m = RECIPE_QUERY_RE.search(clean)
    if not m:
        return None
    dish = (m.group(1) or m.group(2) or "").strip()
    if len(dish) < 2:
        return None

    dish_toks = {w for w in re.findall(r"[a-z0-9]{2,}", dish.lower()) if w not in {"my", "the", "saved", "recipe"}}
    best = None
    best_score = 0
    for entry in knowledge_store.list_entries(include_archived=False):
        if profile != "adult" and entry.get("access_scope") == "adult":
            continue
        is_rec = entry.get("entry_type") == "recipe" or "recipe" in (entry.get("category") or "").lower() or "recipe" in (entry.get("tags") or "").lower()
        title_low = (entry.get("title") or "").lower()
        score = 0
        if dish.lower() in title_low:
            score += 10
        score += sum(3 for t in dish_toks if t in title_low)
        score += sum(1 for t in dish_toks if t in (entry.get("content") or "").lower())
        if is_rec and score > 0:
            score += 4
        if score > best_score:
            best_score = score
            best = entry

    if not best or best_score < 4:
        return None

    parsed = parse_structured_recipe(best["title"], best["content"], provenance="saved_personal")
    vis = build_visual_response(
        response_type="recipe",
        title=best["title"],
        subtitle=f"Saved Personal Recipe · {len(parsed['ingredients'])} ingredients · {len(parsed['steps'])} steps",
        content=parsed,
        source=f"Knowledge Center ({best['category']})",
        freshness="saved",
        terminal_id=terminal_id,
        conversation_id=conversation_id,
        actions=[
            {"id": "next_step", "label": "Next Step"},
            {"id": "prev_step", "label": "Previous Step"},
            {"id": "scale_2x", "label": "Double (2x)"},
            {"id": "close", "label": "Close"},
        ],
    )
    spoken = f"I've pulled up your saved {best['title']} recipe. It's on the screen."
    if parsed["missing_fields"]:
        spoken += f" Note that the saved entry is missing {', '.join(parsed['missing_fields'])}."
    return spoken, vis
