import os

import httpx

_OLLAMA_BASE = (os.environ.get("OLLAMA_HOST") or os.environ.get("OLLAMA_URL")
                or "http://localhost:11434").rstrip("/")

PROVIDERS = {
    "gemini":   {"label": "Google Gemini", "needs_key": True,
                 "models_url": "https://generativelanguage.googleapis.com/v1beta/models",
                 "static": ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"],
                 "litellm_prefix": "gemini/"},
    "groq":     {"label": "Groq", "needs_key": True,
                 "models_url": "https://api.groq.com/openai/v1/models",
                 "static": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "qwen-2.5-32b"],
                 "litellm_prefix": "groq/"},
    "deepseek": {"label": "DeepSeek", "needs_key": True,
                 "models_url": "https://api.deepseek.com/models",
                 "static": ["deepseek-chat", "deepseek-reasoner"],
                 "litellm_prefix": "deepseek/"},
    "openrouter": {"label": "OpenRouter", "needs_key": True,
                   "models_url": "https://openrouter.ai/api/v1/models",
                   "static": ["openai/gpt-4o-mini", "google/gemini-2.5-flash",
                              "meta-llama/llama-3.3-70b-instruct", "anthropic/claude-3.5-sonnet"],
                   "litellm_prefix": "openrouter/"},
    "ollama":   {"label": "Ollama (local)", "needs_key": False,
                 "models_url": f"{_OLLAMA_BASE}/api/tags",
                 "static": ["llama3.1", "qwen2.5"],
                 "litellm_prefix": "ollama/"},
}

# Non-chat Groq / Gemini / OpenRouter ids that cannot run research completions.
_GROQ_BLOCK = ("whisper", "tts", "guard", "playai", "distil-whisper", "prompt-guard", "orpheus")
_GEMINI_BLOCK = ("embed", "imagen", "veo", "aqa", "gecko", "tts", "image-generation")


def list_providers():
    return [{"id": k, "label": v["label"], "needs_key": v["needs_key"]} for k, v in PROVIDERS.items()]


def _is_chat_model(provider: str, model_id: str) -> bool:
    mid = (model_id or "").lower()
    if not mid:
        return False
    if provider == "groq":
        return not any(b in mid for b in _GROQ_BLOCK)
    if provider == "gemini":
        return "gemini" in mid and not any(b in mid for b in _GEMINI_BLOCK)
    if provider == "openrouter":
        # Skip image/audio-only OpenRouter slugs; keep text chat models (including vendor/model ids).
        return not any(b in mid for b in ("embed", "tts", "whisper", "dall-e", "flux", "stable-diffusion"))
    return True


def _prefer_defaults(provider: str, models: list[str]) -> list[str]:
    """Put the provider's known-good chat defaults first so the UI / key-test don't pick a random id."""
    preferred = [m for m in PROVIDERS[provider]["static"] if m in models]
    rest = [m for m in models if m not in preferred]
    return preferred + rest


def _parse_models(provider: str, data: dict) -> list[str]:
    if provider == "ollama":
        ids = [m["name"] for m in data.get("models", []) if m.get("name")]
        return _prefer_defaults(provider, ids) or PROVIDERS[provider]["static"]
    if provider == "gemini":
        ids = []
        for m in data.get("models", []):
            name = (m.get("name") or "").split("/")[-1]
            methods = m.get("supportedGenerationMethods")
            if methods is not None and "generateContent" not in methods:
                continue
            if _is_chat_model(provider, name):
                ids.append(name)
        return _prefer_defaults(provider, ids)
    ids = []
    for m in data.get("data", []):
        mid = m.get("id")
        if not mid or not _is_chat_model(provider, mid):
            continue
        if provider == "openrouter":
            arch = m.get("architecture") or {}
            outputs = arch.get("output_modalities") or []
            if outputs and "text" not in outputs:
                continue
        ids.append(mid)
    return _prefer_defaults(provider, ids)


async def list_models(provider: str, api_key: str | None) -> list[str]:
    cfg = PROVIDERS[provider]
    if cfg["needs_key"] and not api_key:
        return cfg["static"]
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    url = cfg["models_url"]
    if provider == "gemini" and api_key:
        # send the key in a header, NEVER the URL query string — query strings leak into access
        # logs, proxies, and exception/`raise_for_status` messages.
        headers = {"x-goog-api-key": api_key}
    try:
        async with httpx.AsyncClient(timeout=8) as c:
            r = await c.get(url, headers=headers)
            r.raise_for_status()
            models = _parse_models(provider, r.json())
            return models or cfg["static"]
    except Exception:
        return cfg["static"]


def litellm_model(provider: str, model: str) -> str:
    return PROVIDERS[provider]["litellm_prefix"] + model


def pick_chat_model(provider: str, models: list[str] | None) -> str | None:
    """Choose a completion-capable model for key tests and defaults."""
    cfg = PROVIDERS.get(provider) or {}
    candidates = [m for m in (models or []) if _is_chat_model(provider, m)]
    for preferred in cfg.get("static") or []:
        if preferred in candidates:
            return preferred
    return candidates[0] if candidates else (cfg.get("static") or [None])[0]
