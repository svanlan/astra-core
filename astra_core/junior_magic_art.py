"""ASTRA-KIDS Magic Art ('Bring My Drawing to Life!') via Gemini / Nano Banana."""
from __future__ import annotations

import base64
from collections import deque
import os
import time
from typing import Any

GEMINI_VAULT_ID = "junior-gemini-api-key"
DEFAULT_MAGIC_MODELS = (
    "gemini-2.5-flash-image",
    "gemini-2.5-flash-image-preview",
    "gemini-2.0-flash-exp-image-generation",
)

STYLE_PROMPTS = {
    "pixar": (
        "Transform this child's drawing into a vibrant, joyful, high-detail Pixar-style 3D animated movie still! "
        "Keep every main character, vehicle, creature, color, and fun detail from the child's drawing faithfully recognizable, "
        "bringing them to life with warm cinematic lighting, rich textures, and magical wonder. "
        "Strictly 100% G-rated, wholesome, kid-friendly, with zero scary elements and no text watermarks."
    ),
    "comic": (
        "Transform this child's drawing into an exciting, colorful Saturday-morning superhero comic book illustration! "
        "Faithfully preserve the child's characters, cars, rockets, and colors with bold clean ink outlines, dynamic shading, "
        "and vibrant cosmic energy. Strictly 100% G-rated and kid-friendly, no text watermarks."
    ),
    "lego": (
        "Reimagine this child's drawing as a shiny, colorful miniature plastic toy brick diorama (like a master LEGO creation) "
        "photographed in warm studio lighting! Keep the child's subjects, shapes, and colors recognizable made out of gleaming bricks "
        "and playful minifigures. Strictly 100% G-rated and kid-friendly, no text watermarks."
    ),
    "storybook": (
        "Transform this child's drawing into an enchanting painted children's picture book illustration with rich gouache and "
        "watercolor brushwork, twinkling stars, and cozy magical lighting! Keep the child's exact imagination and colors alive. "
        "Strictly 100% G-rated and kid-friendly, no text watermarks."
    ),
}

_recent_calls: deque[float] = deque()
MAX_CALLS_PER_10MIN = 12


def resolve_gemini_key(vault: Any = None) -> tuple[str, str]:
    if vault is not None:
        try:
            rec = vault.resolve(GEMINI_VAULT_ID)
            tok = str((rec or {}).get("token") or "").strip() if isinstance(rec, dict) else ""
            if tok:
                return tok, "vault"
        except Exception:
            pass
    for env_name in ("ASTRA_GEMINI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        val = os.environ.get(env_name, "").strip()
        if val:
            return val, "env"
    return "", "none"


def save_gemini_key(vault: Any, api_key: str) -> None:
    clean = str(api_key or "").strip()
    if not clean or len(clean) < 16 or len(clean) > 256:
        raise ValueError("Enter a valid Gemini API key.")
    if vault is None:
        raise RuntimeError("NEXUS Credential Vault is unavailable.")
    from pydantic import SecretStr
    from .nexus_vault import Credential
    vault.save(
        GEMINI_VAULT_ID,
        Credential(
            description="Gemini / Nano Banana API Key for ASTRA-KIDS Magic Art",
            kind="token",
            token=SecretStr(clean),
        ),
    )


def magic_art_status(vault: Any = None) -> dict[str, Any]:
    key, source = resolve_gemini_key(vault)
    return {
        "configured": bool(key),
        "source": source,
        "model": os.environ.get("ASTRA_GEMINI_IMAGE_MODEL", DEFAULT_MAGIC_MODELS[0]).strip() or DEFAULT_MAGIC_MODELS[0],
        "styles": list(STYLE_PROMPTS.keys()),
    }


async def bring_drawing_to_life(
    png_bytes: bytes,
    style: str = "pixar",
    title: str = "",
    vault: Any = None,
) -> tuple[bytes, str]:
    key, _ = resolve_gemini_key(vault)
    if not key:
        raise ValueError("Magic Art needs a Gemini API key! Dad can paste one in NEXUS → ASTRA-KIDS → Magic Art.")

    now = time.monotonic()
    while _recent_calls and now - _recent_calls[0] > 600:
        _recent_calls.popleft()
    if len(_recent_calls) >= MAX_CALLS_PER_10MIN:
        raise ValueError("Whoa, super artist! Wait a few minutes before using the Magic Wand again.")
    _recent_calls.append(now)

    style_key = str(style or "pixar").strip().lower()
    prompt = STYLE_PROMPTS.get(style_key, STYLE_PROMPTS["pixar"])
    if title and title.strip() and title.strip().lower() not in ("my drawing", "jensen's ipad artwork"):
        prompt += f" The child titled this creation: '{title.strip()[:80]}'."

    b64_in = base64.b64encode(png_bytes).decode("ascii")
    payload = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {"inline_data": {"mime_type": "image/png", "data": b64_in}},
            ],
        }],
        "generationConfig": {
            "responseModalities": ["IMAGE", "TEXT"],
        },
    }

    env_model = os.environ.get("ASTRA_GEMINI_IMAGE_MODEL", "").strip()
    models = [env_model] if env_model else list(DEFAULT_MAGIC_MODELS)
    for m in DEFAULT_MAGIC_MODELS:
        if m not in models:
            models.append(m)

    import httpx
    last_err = "Gemini did not return an image."
    async with httpx.AsyncClient(timeout=httpx.Timeout(45.0, connect=10.0)) as client:
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            try:
                resp = await client.post(url, headers={"x-goog-api-key": key}, json=payload)
            except httpx.HTTPError as exc:
                last_err = f"Could not reach Gemini: {exc}"
                continue
            if resp.status_code == 404:
                last_err = f"Model {model} unavailable"
                continue
            if resp.status_code in (401, 403):
                try:
                    detail = resp.json().get("error", {}).get("message", "")
                except Exception:
                    detail = ""
                raise ValueError(f"Gemini API key was rejected ({detail or 'HTTP ' + str(resp.status_code)}). Check the key in NEXUS → ASTRA-KIDS → Magic Art.")
            if resp.status_code == 429:
                try:
                    detail = resp.json().get("error", {}).get("message", "")
                except Exception:
                    detail = ""
                if "limit: 0" in detail or "quota" in detail.lower() or "billing" in detail.lower():
                    last_err = (
                        "Google AI Studio reports image-generation quota is 0 for this key (billing not linked to the API key's project). "
                        "In aistudio.google.com/apikey click 'Set up billing' on that project to enable Nano Banana!"
                    )
                else:
                    last_err = f"Gemini rate limit (HTTP 429): {detail or 'try again in a moment.'}"
                continue
            if resp.status_code >= 400:
                try:
                    detail = resp.json().get("error", {}).get("message", "")
                except Exception:
                    detail = ""
                last_err = detail or f"Gemini returned HTTP {resp.status_code}"
                continue

            data = resp.json()
            for cand in (data.get("candidates") or []):
                for part in ((cand.get("content") or {}).get("parts") or []):
                    inline = part.get("inlineData") or part.get("inline_data")
                    if inline and inline.get("data"):
                        out_bytes = base64.b64decode(inline["data"])
                        if 64 <= len(out_bytes) <= 12 * 1024 * 1024:
                            mime = str(inline.get("mimeType") or inline.get("mime_type") or "image/png")
                            return out_bytes, mime
            last_err = "Gemini replied without an image — try drawing a little more first!"

    raise RuntimeError(last_err)
