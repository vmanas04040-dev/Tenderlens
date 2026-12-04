"""Multi-provider AI orchestration with SHA-256 disk caching and retry."""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import time
from typing import Any, Optional, Type, TypeVar

import httpx
from pydantic import BaseModel

from core import config

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


def _cache_key(task: str, payload: str, model_hint: str) -> str:
    raw = f"{task}|{model_hint}|{payload}".encode("utf-8", errors="ignore")
    return hashlib.sha256(raw).hexdigest()


def _read_cache(key: str) -> Optional[dict[str, Any]]:
    path = config.CACHE_DIR / f"{key}.json"
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
    return None


def _write_cache(key: str, data: dict[str, Any]) -> None:
    path = config.CACHE_DIR / f"{key}.json"
    try:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:
        logger.warning("Failed to write cache %s: %s", key, exc)


def _strip_code_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


class LLMClient:
    """Provider chain: Gemini -> Groq -> OpenRouter -> Regex fallback."""

    def __init__(self, gemini_api_key: Optional[str] = None) -> None:
        self.gemini_api_key = (gemini_api_key or config.GEMINI_API_KEY).strip()
        self.groq_api_key = config.GROQ_API_KEY
        self.openrouter_api_key = config.OPENROUTER_API_KEY
        self.last_provider_used = "regex"
        self.used_providers: list[str] = []

    def _record_provider(self, provider: str) -> None:
        self.last_provider_used = provider
        if provider not in self.used_providers:
            self.used_providers.append(provider)

    def _call_gemini_text(
        self,
        prompt: str,
        schema_cls: Optional[Type[T]] = None,
    ) -> str:
        if not self.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY not configured")

        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.gemini_api_key)
        gen_config = types.GenerateContentConfig(temperature=0.1)
        if schema_cls is not None:
            gen_config.response_mime_type = "application/json"
            gen_config.response_schema = schema_cls

        last_exc: Optional[Exception] = None
        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=config.GEMINI_MODEL,
                    contents=prompt,
                    config=gen_config,
                )
                if response.text:
                    return response.text
                raise RuntimeError("Empty response from Gemini")
            except Exception as exc:
                last_exc = exc
                msg = str(exc)
                if "404" in msg or "NOT_FOUND" in msg:
                    break
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                    # Wait briefly only once if fallback providers exist, else cap wait so UI never hangs
                    if self.groq_api_key or self.openrouter_api_key:
                        break  # immediately fail over to Groq/OpenRouter
                    if attempt == 0:
                        logger.warning("Gemini 429 rate limit hit; pacing 12s before single retry...")
                        time.sleep(12.0)
                        continue
                    break
                if attempt < 2:
                    sleep_s = 1.5 * (2 ** attempt)
                    logger.warning("Gemini (%s) retry %d after error: %s", config.GEMINI_MODEL, attempt + 1, exc)
                    time.sleep(sleep_s)
        raise last_exc or RuntimeError("Gemini failed after retries")

    def _call_gemini_vision(self, prompt: str, image_b64: str, mime_type: str) -> str:
        if not self.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY not configured")

        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.gemini_api_key)
        image_bytes = base64.b64decode(image_b64)
        part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)

        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=config.GEMINI_MODEL,
                    contents=[prompt, part],
                    config=types.GenerateContentConfig(temperature=0.1),
                )
                if response.text:
                    return response.text
                raise RuntimeError("Empty vision response from Gemini")
            except Exception as exc:
                msg = str(exc)
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                    if attempt == 0:
                        time.sleep(12.0)
                        continue
                    raise
                if attempt == 2:
                    raise
                time.sleep(1.5 * (2 ** attempt))
        raise RuntimeError("Gemini vision failed after retries")

    def _call_openai_compat(
        self,
        url: str,
        api_key: str,
        model: str,
        prompt: str,
        json_mode: bool = False,
    ) -> str:
        if not api_key:
            raise RuntimeError(f"API key not configured for {model}")

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        body: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}

        for attempt in range(2):
            try:
                with httpx.Client(timeout=60.0) as client:
                    resp = client.post(url, headers=headers, json=body)
                    if resp.status_code == 400 and json_mode:
                        body.pop("response_format", None)
                        resp = client.post(url, headers=headers, json=body)
                    resp.raise_for_status()
                    data = resp.json()
                    return data["choices"][0]["message"]["content"]
            except Exception as exc:
                if attempt == 0 and ("10054" in str(exc) or isinstance(exc, httpx.TransportError)):
                    time.sleep(1.5)
                    continue
                raise
        raise RuntimeError(f"Provider call failed for {model}")

    def transcribe_image(self, image_b64: str, mime_type: str, context_hint: str = "") -> Optional[str]:
        """Step 1 of two-step vision: transcribe scanned page or drawing into plain text."""
        prompt = (
            "You are a precision technical OCR and engineering drawing transcriber. "
            "Transcribe ALL visible text, tables, dimensions, elevation levels, pump tags, "
            "flow rates, heads, pipe sizes, and notes from this image verbatim. "
            "If the image is rotated, read it in its natural orientation. "
            "Preserve table rows using '|' separators. Do NOT invent or guess illegible text.\n"
            f"Context: {context_hint}"
        )
        key = _cache_key("vision_transcribe", f"{mime_type}|{context_hint}|{image_b64[:256]}|{len(image_b64)}", config.GEMINI_MODEL)
        cached = _read_cache(key)
        if cached and "text" in cached:
            self.last_provider_used = cached.get("provider", "gemini")
            return cached["text"]

        try:
            text = self._call_gemini_vision(prompt, image_b64, mime_type)
            self.last_provider_used = "gemini"
            _write_cache(key, {"text": text, "provider": "gemini"})
            return text
        except Exception as exc:
            logger.warning("Vision transcription failed: %s", exc)
            return None

    def generate_structured(
        self,
        task_name: str,
        prompt: str,
        schema_cls: Type[T],
    ) -> Optional[T]:
        """Run structured JSON extraction across the provider chain with caching."""
        schema_json = json.dumps(schema_cls.model_json_schema(), sort_keys=True)
        key = _cache_key(task_name, f"{prompt}\n{schema_json}", config.GEMINI_MODEL)
        cached = _read_cache(key)
        if cached and "payload" in cached:
            try:
                self._record_provider(cached.get("provider", "gemini"))
                return schema_cls.model_validate(cached["payload"])
            except Exception:
                pass

        json_prompt = (
            f"{prompt}\n\n"
            f"Return ONLY valid JSON matching this JSON Schema:\n{schema_json}"
        )

        for provider in config.PROVIDER_CHAIN:
            if provider == "regex":
                # Caller handles deterministic regex baseline when None is returned
                self._record_provider("regex")
                return None
            try:
                if provider == "gemini":
                    raw = self._call_gemini_text(prompt, schema_cls=schema_cls)
                elif provider == "groq":
                    raw = self._call_openai_compat(
                        "https://api.groq.com/openai/v1/chat/completions",
                        self.groq_api_key,
                        config.GROQ_MODEL,
                        json_prompt,
                        json_mode=True,
                    )
                elif provider == "openrouter":
                    raw = self._call_openai_compat(
                        "https://openrouter.ai/api/v1/chat/completions",
                        self.openrouter_api_key,
                        config.OPENROUTER_MODEL,
                        json_prompt,
                        json_mode=True,
                    )
                else:
                    continue

                parsed = json.loads(_strip_code_fences(raw))
                validated = schema_cls.model_validate(parsed)
                self._record_provider(provider)
                _write_cache(key, {"payload": validated.model_dump(), "provider": provider})
                return validated
            except Exception as exc:
                logger.warning("Provider %s failed for %s: %s", provider, task_name, exc)
                continue

        self._record_provider("regex")
        return None
