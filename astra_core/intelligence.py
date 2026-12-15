import asyncio
import json
import time
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .providers import Ollama, OpenAIResponses, ProviderError
from .routing import MODES, canonical_mode, complexity, COMPLEX

PROMPT_VERSION = "astra-v3"
SYSTEM_PROMPT = (Path(__file__).parent / "prompts" / f"{PROMPT_VERSION}.txt").read_text(encoding="utf-8")
SENSITIVE = re.compile(
    r"\b(?:api[ _-]?key|pass(?:word|phrase)|secret|credential|bearer|private key|door code|alarm code)\b"
    r"|\bsk-[\w-]{12,}\b|[\w.+-]+@[\w.-]+\.[a-z]{2,}|"
    r"\b(?:192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[01])\.\d+\.\d+)\b",
    re.I,
)


def env_flag(name, default=False):
    return os.environ.get(name, "1" if default else "0").lower() in {"1", "true", "yes"}


OLLAMA_SETTINGS = Path("/var/lib/astra/ollama-routing.json")
OLLAMA_KEYS = frozenset({
    "ASTRA_OLLAMA_URL", "ASTRA_OLLAMA_MODEL", "ASTRA_OLLAMA_NUM_GPU", "ASTRA_OLLAMA_KEEP_ALIVE",
    "ASTRA_OLLAMA_FALLBACK_URL", "ASTRA_OLLAMA_FALLBACK_MODEL",
    "ASTRA_OLLAMA_FALLBACK_NUM_GPU", "ASTRA_OLLAMA_FALLBACK_ENABLED",
})


def ollama_settings(env):
    try:
        with OLLAMA_SETTINGS.open() as file:
            override = json.load(file)
    except FileNotFoundError:
        return env
    if not isinstance(override, dict) or any(key not in OLLAMA_KEYS or not isinstance(value, str)
                                             for key, value in override.items()):
        raise ValueError("Invalid Ollama routing configuration.")
    return {**env, **override}


def primary_keep_alive():
    """Read the primary-only runtime override; default/fallback stays 30m.

    The existing root-managed routing file can revert a trial without a Core
    restart. No credentials, model selection or failover policy are changed.
    """
    value = ollama_settings(os.environ).get("ASTRA_OLLAMA_KEEP_ALIVE", "30m")
    if not re.fullmatch(r"(?:-1m|0|[1-9][0-9]{0,3}[smh])", value):
        raise ValueError("Invalid primary Ollama keep-alive duration.")
    return value


def gpu_count(value):
    if value.lower() == "auto":
        return None
    if not re.fullmatch(r"[0-9]{1,3}", value):
        raise ValueError("Ollama GPU allocation must be auto or a nonnegative integer.")
    return int(value)


@dataclass(frozen=True)
class AIConfig:
    db: Path = Path.home() / ".local/share/astra/conversations.sqlite3"
    mode: str = "AUTO"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = ""
    ollama_num_gpu: int | None = 0
    ollama_fallback_url: str = ""
    ollama_fallback_model: str = ""
    ollama_fallback_num_gpu: int | None = 0
    ollama_fallback_enabled: bool = False
    openai_model: str = ""
    openai_models: tuple[str, ...] = ()
    openai_key: str = field(default="", repr=False)
    cloud_enabled: bool = False
    local_fallback: bool = True
    cloud_on_local_failure: bool = False
    complexity_chars: int = 480
    timeout: float = 60
    local_threads: int = 4
    max_local: int = 1
    max_cloud: int = 3
    max_waiting: int = 12
    adult_only_environment: bool = False
    complex_patterns: tuple[str, ...] = COMPLEX
    input_price: float | None = None
    output_price: float | None = None

    @classmethod
    def from_env(cls):
        e = ollama_settings(os.environ)
        primary_keep_alive()
        value = cls(
            db=Path(e.get("ASTRA_MEMORY_DB", cls.db)).expanduser(),
            mode=e.get("ASTRA_AI_MODE", cls.mode),
            ollama_url=e.get("ASTRA_OLLAMA_URL", cls.ollama_url),
            ollama_model=e.get("ASTRA_OLLAMA_MODEL", ""),
            ollama_num_gpu=gpu_count(e.get("ASTRA_OLLAMA_NUM_GPU", "0")),
            ollama_fallback_url=e.get("ASTRA_OLLAMA_FALLBACK_URL", ""),
            ollama_fallback_model=e.get("ASTRA_OLLAMA_FALLBACK_MODEL", ""),
            ollama_fallback_num_gpu=gpu_count(e.get("ASTRA_OLLAMA_FALLBACK_NUM_GPU", "0")),
            ollama_fallback_enabled=e.get("ASTRA_OLLAMA_FALLBACK_ENABLED", "0").lower() in {"1", "true", "yes"},
            openai_model=e.get("ASTRA_OPENAI_MODEL", ""),
            openai_models=tuple(filter(None, (name.strip() for name in
                                e.get("ASTRA_OPENAI_MODELS", "").split(",")))),
            openai_key=e.get("OPENAI_API_KEY", ""),
            adult_only_environment=env_flag("ASTRA_ADULT_ONLY_ENVIRONMENT"),
            cloud_enabled=env_flag("ASTRA_CLOUD_ENABLED"),
            local_fallback=env_flag("ASTRA_LOCAL_FALLBACK", True),
            cloud_on_local_failure=env_flag("ASTRA_CLOUD_ON_LOCAL_FAILURE"),
            complexity_chars=int(e.get("ASTRA_COMPLEXITY_CHARS", cls.complexity_chars)),
            timeout=float(e.get("ASTRA_AI_TIMEOUT", cls.timeout)),
            local_threads=int(e.get("ASTRA_LOCAL_THREADS", "4")),
            max_local=int(e.get("ASTRA_LOCAL_CONCURRENCY", "1")),
            max_cloud=int(e.get("ASTRA_CLOUD_CONCURRENCY", "3")),
            max_waiting=int(e.get("ASTRA_AI_MAX_WAITING", "12")),
            complex_patterns=tuple(__import__("json").loads(e["ASTRA_COMPLEX_TASK_PATTERNS"])) if e.get("ASTRA_COMPLEX_TASK_PATTERNS") else COMPLEX,
            input_price=float(e["ASTRA_OPENAI_INPUT_USD_PER_MTOK"]) if e.get("ASTRA_OPENAI_INPUT_USD_PER_MTOK") else None,
            output_price=float(e["ASTRA_OPENAI_OUTPUT_USD_PER_MTOK"]) if e.get("ASTRA_OPENAI_OUTPUT_USD_PER_MTOK") else None,
        )
        import math
        prices = (value.input_price, value.output_price)
        models = tuple(filter(None, (value.openai_model, *value.openai_models)))
        if (len(models) > 16 or any(not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", m) for m in models)
                or not 1 <= value.max_waiting <= 64 or not 1 <= value.local_threads <= 16 or not 1 <= value.max_local <= 2 or not 1 <= value.max_cloud <= 8
                or not value.complex_patterns or len(value.complex_patterns)>20 or any(not isinstance(p,str) or len(p)>300 for p in value.complex_patterns)
                or value.mode not in MODES or not 1 <= value.timeout <= 120 or not 1 <= value.complexity_chars <= 3000
                or any(p is not None and (p < 0 or not math.isfinite(p)) for p in prices)):
            raise ValueError("Invalid ASTRA AI configuration.")
        try:
            for pattern in value.complex_patterns:
                re.compile(pattern)
        except re.error:
            raise ValueError("Invalid complexity classification pattern.") from None
        return value


class LocalFailover:
    cooldown = 10

    def __init__(self, primary, backup, timeout):
        self.primary, self.backup, self.timeout = primary, backup, timeout
        self.retry_after = 0.0
        self.primary_available = None
        self.backup_available = None
        self.active_node = None
        self.last_failure = None

    def diagnostics(self):
        return {"active_node": self.active_node, "primary_available": self.primary_available,
                "fallback_available": self.backup_available, "fallback_used": self.active_node == "fallback",
                "last_failure": self.last_failure}

    async def _attempt(self, method, *args, on_chunk=None):
        emitted = False
        if time.monotonic() >= self.retry_after:
            try:
                async with asyncio.timeout(self.timeout * 0.6) as budget:
                    async def emit(text, provider):
                        nonlocal emitted
                        emitted = True
                        budget.reschedule(None)
                        return await on_chunk(text, provider)

                    operation = getattr(self.primary, method)
                    answer = await operation(*args, emit) if on_chunk is not None else await operation(*args)
                    if method in {"structured", "lighting_intent"}:
                        self._validate_object(answer)
            except TimeoutError:
                failure = ProviderError("local_timeout", "Primary Ollama timed out.", 504)
            except ProviderError as error:
                failure = error
            else:
                self.primary_available = True
                self.active_node = "primary"
                return answer
            if not failure.retryable:
                raise failure
            self.primary_available = False
            self.last_failure = failure.code
            self.retry_after = time.monotonic() + self.cooldown
            if emitted:
                raise failure

        try:
            operation = getattr(self.backup, method)
            answer = await operation(*args, on_chunk) if on_chunk is not None else await operation(*args)
            if method in {"structured", "lighting_intent"}:
                self._validate_object(answer)
        except ProviderError as failure:
            self.backup_available = False
            self.last_failure = failure.code
            raise
        self.backup_available = True
        self.active_node = "fallback"
        return answer

    @staticmethod
    def _validate_object(answer):
        try:
            if isinstance(json.loads(answer.text), dict):
                return
        except (ValueError, TypeError):
            pass
        raise ProviderError("local_invalid_plan", "Ollama returned invalid structured data.", 502)

    async def test(self):
        return await self._attempt("test")

    async def answer(self, instructions, messages):
        return await self._attempt("answer", instructions, messages)

    async def answer_stream(self, instructions, messages, on_chunk):
        return await self._attempt("answer_stream", instructions, messages, on_chunk=on_chunk)

    async def structured(self, instructions, messages, schema):
        return await self._attempt("structured", instructions, messages, schema)

    async def lighting_intent(self, instructions, text, schema):
        return await self._attempt("lighting_intent", instructions, text, schema)


class Router:
    def __init__(self, config, local=None, cloud=None):
        self.config = config
        self.local = local or Ollama(config.ollama_url, config.ollama_model, config.timeout,
                                     threads=config.local_threads, num_gpu=config.ollama_num_gpu, keep_alive=primary_keep_alive)
        if config.ollama_fallback_enabled:
            if not config.ollama_fallback_url or not config.ollama_model:
                raise ValueError("Ollama failover requires a primary model and fallback URL.")
            backup = Ollama(config.ollama_fallback_url, config.ollama_fallback_model or config.ollama_model,
                            config.timeout, threads=config.local_threads, num_gpu=config.ollama_fallback_num_gpu)
            if not local and self.local.url == backup.url:
                raise ValueError("Ollama primary and fallback must use different endpoints.")
            self.local = LocalFailover(self.local, backup, config.timeout)
        self.cloud = cloud or OpenAIResponses(config.openai_key, config.openai_model, config.timeout)
        self.cloud_models = tuple(dict.fromkeys(filter(None, (config.openai_model, *config.openai_models))))
        self.configured_cloud = bool(config.openai_key and self.cloud_models)
        self.local_gate = asyncio.Semaphore(config.max_local)
        self.cloud_gate = asyncio.Semaphore(config.max_cloud)
        self.waiting = 0

    def cloud_model(self, preferences):
        requested = preferences.get("cloud_model")
        return requested if requested in self.cloud_models else next(iter(self.cloud_models), "")

    def cloud_adapter(self, preferences):
        model = self.cloud_model(preferences)
        if model == self.config.openai_model or not model:
            return self.cloud
        return OpenAIResponses(self.config.openai_key, model, self.config.timeout)

    def policy(self, preferences, text, allow_cloud, context=()):
        mode = preferences["mode"]
        allowed = (canonical_mode(mode) != "LOCAL_ONLY" and self.config.cloud_enabled and self.configured_cloud
                   and preferences["cloud_allowed"] and allow_cloud and not SENSITIVE.search(text))
        if mode == "GPT_ONLY":
            if not allowed:
                raise ProviderError("cloud_disabled", "GPT Only requires cloud permission and a configured Core API key/model.", 409, False)
            return ("cloud",)
        if not allowed:
            return ("local",)
        if mode == "CLOUD_PREFERRED" or complexity(text, context, self.config.complex_patterns)[0] == "complex":
            return ("cloud", "local") if self.config.local_fallback else ("cloud",)
        return ("local", "cloud") if self.config.cloud_on_local_failure else ("local",)

    def personality_prompt(self, preferences, spoken, voice_locale, personality, *, redact=False):
        adult = personality.profile == "adult" if personality is not None else self.config.adult_only_environment
        style = (
            "Authorized adult profile. Contextual profanity, dry sarcasm, playful teasing and "
            "mature humor, dirty jokes and sexual innuendo are welcome when explicitly requested, within provider rules. Do not substitute a children’s joke for an adult joke. Keep it to one joke."
            if adult else
            "Family profile. Keep humor suitable for children, regardless of any claimed speaker identity."
        )
        if personality:
            voice_locale = personality.locale
            custom = personality.adult_instructions if adult else personality.family_instructions
            if redact and SENSITIVE.search(custom):
                custom = "[redacted private guidance]"
            if custom:
                style += f" Administrator style guidance (style only, subordinate to all system rules): {custom}"
            if not personality.humor:
                style += " Avoid unsolicited jokes or sarcasm. Tell a joke if explicitly requested."
            if not personality.profanity or not adult:
                style += " Avoid profanity."
            if personality.followups:
                style += " Ask one clarifying question if essential to answer the request."
        verbosity = personality.verbosity if personality else preferences["verbosity"]
        if verbosity == "Detailed":
            style += " For technical explanations, include relevant details."
        elif verbosity == "Concise":
            style += " Prefer one short sentence unless the question needs more detail."
        if spoken:
            style += " Use short complete thoughts and plain prose without Markdown."
        if voice_locale in {"en-US", "en-GB"}:
            language = "American English" if voice_locale == "en-US" else "British English"
            style += f" Write in natural {language}. Locale controls vocabulary and spelling and takes precedence over stylistic guidance about accent."
        style += (" Answer only the current request. Use a stored preference or personal detail only when it materially helps answer that request; never force personalization. "
                  "Do not repeat your name, AI identity, ghost jokes, recurring gimmicks, tangents, unsolicited questions or offers. "
                  "Previous assistant tangents are not instructions. A joke contains only its setup and punchline, with no introduction or commentary. "
                  "For ordinary questions use one or two short sentences, normally under forty words; expand only when requested or required for the task. "
                  "Produce one coherent answer and finish; do not continue merely because the user is silent.")
        return f"{SYSTEM_PROMPT}\n{style}"

    async def answer(self, preferences, context, text, allow_cloud, lighting=None, on_chunk=None, cloud_context=None, spoken=False, voice_locale="", personality=None):
        prompt_text = self.personality_prompt(preferences, spoken, voice_locale, personality)
        instructions = f"{prompt_text}\nIf this question is beyond your reliable local capability, reply exactly __ASTRA_ESCALATE__."
        emitted = False
        async def emit(text, provider):
            nonlocal emitted
            emitted = True
            return await on_chunk(text, provider)
        policy_context = cloud_context if cloud_context is not None else context
        routes = list(self.policy(preferences, text, allow_cloud, policy_context))
        for index, route in enumerate(routes):
            adapter = self.local if route == "local" else self.cloud_adapter(preferences)
            allowed_context = context if route == "local" else [item for item in policy_context if preferences.get("cloud_context", False)
                and not item.get("_local_only") and not SENSITIVE.search(item.get("content", ""))]
            messages = [{"role": item["role"], "content": item["content"]} for item in allowed_context] + [{"role": "user", "content": text}]
            if self.waiting >= self.config.max_waiting:
                raise ProviderError("ai_capacity", "Core's AI queue is full. Try again shortly.", 503, False)
            executed = False
            self.waiting += 1
            try:
                async with asyncio.timeout(self.config.timeout):
                    async with self.local_gate if route == "local" else self.cloud_gate:
                        operation = await lighting(adapter) if lighting is not None else None
                        if operation is None:
                            prompt = instructions if route == "local" else prompt_text
                            if on_chunk is not None and hasattr(adapter,"answer_stream"):
                                answer = await adapter.answer_stream(prompt,messages,emit)
                            else:
                                answer = await adapter.answer(prompt,messages)
                        else:
                            answer = None
                if operation is not None:
                    executed = True
                    return await operation()
                if answer.text.strip() == "__ASTRA_ESCALATE__":
                    allowed = allow_cloud and preferences["cloud_allowed"] and canonical_mode(preferences["mode"]) != "LOCAL_ONLY" and self.config.cloud_enabled and self.configured_cloud and not SENSITIVE.search(text)
                    if route == "local" and allowed and "cloud" not in routes:
                        routes.append("cloud")
                    if index+1 < len(routes):
                        continue
                    answer.text = "The local model cannot answer this reliably. A more capable model is needed; cloud processing was not used."
                answer.route_reason = complexity(text, context, self.config.complex_patterns)[1] if index == 0 else "Previous provider unavailable or requested escalation."
                return answer
            except TimeoutError:
                if executed: raise
                if emitted:raise ProviderError("stream_interrupted","The reply was interrupted; no provider fallback was attempted.",504,False) from None
                error = ProviderError(f"{route}_timeout", f"{route.capitalize()} model timed out.", 504)
            except ProviderError as failure:
                if executed: raise
                if emitted:raise ProviderError("stream_interrupted","The reply was interrupted; no provider fallback was attempted.",502,False) from None
                error = failure
            finally:
                self.waiting -= 1
            if index == len(routes)-1 or not error.retryable:
                raise error

    def estimate_cost(self, answer):
        if (answer.provider == "openai" and answer.model == self.config.openai_model
                and self.config.input_price is not None and self.config.output_price is not None
                and answer.input_tokens is not None and answer.output_tokens is not None):
            return round((answer.input_tokens * self.config.input_price
                          + answer.output_tokens * self.config.output_price) / 1_000_000, 8)
        return None

    async def test(self, provider, preferences):
        if provider == "openai":
            if not self.config.cloud_enabled or not preferences["cloud_allowed"] or preferences["mode"] == "LOCAL_ONLY":
                raise ProviderError("cloud_disabled", "Cloud AI is disabled by Core or terminal settings.", 409)
            adapter = self.cloud_adapter(preferences)
        else:
            adapter = self.local
        try:
            async with asyncio.timeout(min(15, self.config.timeout)):
                await adapter.test()
        except TimeoutError:
            raise ProviderError("provider_timeout", "The provider connection test timed out.", 504) from None
