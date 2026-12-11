"""Async provider adapters. Structured plans are validated and executed by Core only."""

import ipaddress
import json
import time
import re
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlsplit

import httpx


class ProviderError(Exception):
    def __init__(self, code, message, status=503, retryable=True):
        super().__init__(message)
        self.code, self.message, self.status, self.retryable = code, message, status, retryable


@dataclass
class Answer:
    text: str
    provider: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    lighting: dict | None = None
    tool: dict | None = None
    route_reason: str = ""
    metrics: dict | None = None


class Provider(Protocol):
    async def test(self) -> None: ...
    async def answer(self, instructions: str, messages: list[dict]) -> Answer: ...


def local_url(value):
    url = urlsplit(value)
    try:
        address = ipaddress.ip_address(url.hostname or "")
    except ValueError:
        address = None
    private_networks = tuple(map(ipaddress.ip_network, (
        "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7",
    )))
    allowed = url.hostname == "localhost" or (address and (
        address.is_loopback or any(address in network for network in private_networks)
    ))
    if (not allowed or url.scheme not in ("http", "https") or url.path not in ("", "/")
            or url.username is not None or url.password is not None or url.query or url.fragment
            or url.port == 0):
        raise ValueError("Ollama URL must be a loopback or private IP base URL.")
    return value.rstrip("/")


class Ollama:
    def __init__(self, url, model, timeout, transport=None, *, threads=4, context=8192, predict=768, keep_alive="30m", num_gpu=0):
        self.url, self.model, self.timeout = local_url(url), model, timeout
        self.transport = transport
        self.keep_alive = keep_alive
        self.num_gpu = num_gpu
        self.http_timeout = httpx.Timeout(timeout, connect=min(2, timeout))
        self.threads, self.context, self.predict = threads, context, predict
        if model and (not re.fullmatch(r"[\w./:-]{1,128}", model, re.ASCII)
                      or re.search(r"(^|[:/_-])cloud($|[:/_-])", model, re.I)):
            raise ValueError("Select an installed local Ollama model.")

    def options(self, *, conversation=False):
        options = {"num_ctx": self.context, "num_predict": self.predict, "num_thread": self.threads}
        if conversation:
            options.update(temperature=0.55, repeat_penalty=1.08)
        if self.num_gpu is not None:
            options["num_gpu"] = self.num_gpu
        return options

    async def _request(self, method, path, **kwargs):
        try:
            async with httpx.AsyncClient(base_url=self.url, timeout=self.http_timeout, trust_env=False,
                                         transport=self.transport) as client:
                result = await client.request(method, path, **kwargs)
                result.raise_for_status()
                return result.json()
        except httpx.TimeoutException:
            raise ProviderError("local_timeout", "Ollama timed out.", 504) from None
        except httpx.HTTPStatusError as error:
            if error.response.status_code == 404 and path == "/api/chat":
                raise ProviderError("local_model_missing", "The configured Ollama model is not installed.") from None
            raise ProviderError("local_http_error", "Ollama rejected the request.") from None
        except (httpx.RequestError, ValueError):
            raise ProviderError("local_unavailable", "Ollama is unreachable or returned an invalid reply.") from None

    async def test(self):
        if not self.model:
            raise ProviderError("local_unconfigured", "Set ASTRA_OLLAMA_MODEL on Core.")
        data = await self._request("GET", "/api/tags")
        models = data.get("models") if isinstance(data, dict) else None
        if not isinstance(models, list):
            raise ProviderError("local_unavailable", "Ollama returned an invalid model list.")
        names = {item.get("name") or item.get("model") for item in models if isinstance(item, dict)}
        expected = self.model if ":" in self.model.rsplit("/", 1)[-1] else self.model + ":latest"
        if expected not in names and self.model not in names:
            raise ProviderError("local_model_missing", "The configured Ollama model is not installed.")

    async def _chat(self, instructions, messages, schema=None):
        await self.test()
        body = {
            "model": self.model, "stream": False,
            "messages": [{"role": "system", "content": instructions}, *messages],
            "options": self.options(conversation=schema is None),
            "think": False, "keep_alive": self.keep_alive() if callable(self.keep_alive) else self.keep_alive,
        }
        if schema is not None:
            body["format"] = schema
            body["options"]["temperature"] = 0
        data = await self._request("POST", "/api/chat", json=body)
        message = data.get("message") if isinstance(data, dict) else None
        text = message.get("content") if isinstance(message, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise ProviderError("local_empty", "Ollama returned no usable answer.")
        return Answer(text, "ollama", data.get("model") or self.model,
                      data.get("prompt_eval_count"), data.get("eval_count"))

    async def answer(self, instructions, messages):
        return await self._chat(instructions, messages)

    async def answer_stream(self, instructions, messages, on_chunk):
        await self.test()
        body = {"model":self.model,"stream":True,"think":False,"keep_alive":self.keep_alive() if callable(self.keep_alive) else self.keep_alive,
                "messages":[{"role":"system","content":instructions},*messages],
                "options":self.options(conversation=True)}
        start=time.monotonic();first=None;parts=[];last={};pending="";sentinel="__ASTRA_ESCALATE__";limited=False
        try:
            async with httpx.AsyncClient(base_url=self.url,timeout=self.http_timeout,trust_env=False,transport=self.transport) as client:
                async with client.stream("POST","/api/chat",json=body) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line:continue
                        last=json.loads(line)
                        if not isinstance(last, dict) or not isinstance(last.get("message", {}), dict):
                            raise ValueError
                        if last.get("error"):raise ProviderError("local_stream_error","Ollama could not complete the reply.")
                        text=last.get("message",{}).get("content","")
                        if not isinstance(text,str):raise ValueError
                        if text:
                            if first is None:first=time.monotonic()-start
                            parts.append(text);pending+=text
                            if sum(map(len,parts))>6000:raise ProviderError("local_reply_limit","Reply exceeded the configured text limit.",502,False)
                            if not sentinel.startswith(pending.strip()):
                                keep_going=await on_chunk(pending,"ollama");pending=""
                                if keep_going is False:
                                    limited=True;break
                    if pending and pending.strip()!=sentinel:await on_chunk(pending,"ollama")
        except httpx.TimeoutException:raise ProviderError("local_timeout","Ollama timed out.",504) from None
        except (httpx.HTTPError,ValueError):raise ProviderError("local_unavailable","Ollama streaming was interrupted.") from None
        text="".join(parts)
        if limited:
            return Answer(text,"ollama",last.get("model") or self.model,None,None,
                          metrics={"first_token_ms":round((first or 0)*1000),"total_ms":round((time.monotonic()-start)*1000),"response_bounded":True})
        if not text.strip() or not last.get("done"):raise ProviderError("local_stream_incomplete","Ollama ended before completing the reply.")
        metrics={"first_token_ms":round((first or 0)*1000),"load_ms":round(last.get("load_duration",0)/1e6),
                 "prompt_ms":round(last.get("prompt_eval_duration",0)/1e6),"generation_ms":round(last.get("eval_duration",0)/1e6),
                 "total_ms":round((time.monotonic()-start)*1000),"prompt_characters":sum(len(m["content"]) for m in body["messages"])}
        return Answer(text,"ollama",last.get("model") or self.model,last.get("prompt_eval_count"),last.get("eval_count"),metrics=metrics)

    async def structured(self, instructions, messages, schema):
        return await self._chat(instructions, messages, schema)

    async def lighting_intent(self, instructions, text, schema):
        return await self._chat(instructions, [{"role": "user", "content": text}], schema)


class OpenAIResponses:
    def __init__(self, key, model, timeout, client_factory=None):
        self.key, self.model, self.timeout = key, model, timeout
        self.client_factory = client_factory

    def require_configuration(self):
        if not self.key:
            raise ProviderError("cloud_key_missing", "OPENAI_API_KEY is missing on Core.", retryable=False)
        if not self.model:
            raise ProviderError("cloud_model_missing", "Set ASTRA_OPENAI_MODEL on Core.", retryable=False)

    async def _call(self, operation):
        from openai import (APIConnectionError, APIStatusError, APITimeoutError, AsyncOpenAI,
                            AuthenticationError, RateLimitError)

        self.require_configuration()
        factory = self.client_factory or AsyncOpenAI
        try:
            async with factory(api_key=self.key, timeout=self.timeout, max_retries=0,
                               base_url="https://api.openai.com/v1") as client:
                return await operation(client)
        except APITimeoutError:
            raise ProviderError("cloud_timeout", "OpenAI timed out.", 504) from None
        except RateLimitError:
            raise ProviderError("cloud_rate_limit", "OpenAI rate limit reached. Try again later.", 429) from None
        except AuthenticationError:
            raise ProviderError("cloud_auth", "OpenAI rejected the server API key.", retryable=False) from None
        except APIConnectionError:
            raise ProviderError("cloud_unreachable", "Core cannot reach OpenAI.") from None
        except APIStatusError as error:
            raise ProviderError("cloud_error", "OpenAI rejected the request.",
                                retryable=error.status_code >= 500) from None

    async def test(self):
        await self._call(lambda client: client.models.retrieve(self.model))

    async def _response(self, instructions, messages, **options):
        response = await self._call(lambda client: client.responses.create(
            model=self.model, instructions=instructions, input=messages, store=False,
            max_output_tokens=1200, **options,
        ))
        if not response.output_text.strip():
            raise ProviderError("cloud_empty", "OpenAI returned no usable answer.")
        usage = response.usage
        return Answer(response.output_text, "openai", response.model or self.model,
                      usage.input_tokens if usage else None, usage.output_tokens if usage else None)

    async def answer(self, instructions, messages):
        return await self._response(instructions, messages)

    async def answer_stream(self, instructions, messages, on_chunk):
        async def generate(client):
            parts=[];response=None;start=time.monotonic();first=None;limited=False
            stream=await client.responses.create(model=self.model,instructions=instructions,input=messages,store=False,max_output_tokens=1200,stream=True)
            async with stream:
                async for event in stream:
                    if event.type=="response.output_text.delta":
                        text=event.delta
                        if first is None:first=time.monotonic()-start
                        parts.append(text)
                        if sum(map(len,parts))>6000:raise ProviderError("cloud_reply_limit","Reply exceeded the text limit.",502,False)
                        if await on_chunk(text,"openai") is False:
                            limited=True;break
                    elif event.type=="response.completed":response=event.response
                    elif event.type in {"error","response.failed","response.incomplete"}:
                        raise ProviderError("cloud_stream_error","OpenAI could not complete the reply.",502,False)
            if limited:
                return Answer("".join(parts),"openai",self.model,None,None,
                              metrics={"first_token_ms":round((first or 0)*1000),"total_ms":round((time.monotonic()-start)*1000),"response_bounded":True})
            if response is None or not parts:raise ProviderError("cloud_stream_incomplete","OpenAI ended before completing the reply.")
            usage=response.usage
            return Answer("".join(parts),"openai",response.model or self.model,
                          usage.input_tokens if usage else None,usage.output_tokens if usage else None,
                          metrics={"first_token_ms":round((first or 0)*1000),"total_ms":round((time.monotonic()-start)*1000)})
        return await self._call(generate)

    async def structured(self, instructions, messages, schema):
        return await self._response(instructions, messages,
            text={"format":{"type":"json_schema","name":"assistant_command","schema":schema,"strict":False}})

    async def lighting_intent(self, instructions, text, schema):
        return await self._response(
            instructions, [{"role": "user", "content": text}],
            text={"format": {"type": "json_schema", "name": "lighting_intent", "schema": schema, "strict": False}},
        )
