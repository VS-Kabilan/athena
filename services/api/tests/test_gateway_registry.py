import pytest, respx, httpx
from athena.gateway.registry import list_providers, list_models

def test_list_providers_includes_core():
    ids = {p["id"] for p in list_providers()}
    assert {"gemini", "groq", "deepseek", "openrouter", "ollama"} <= ids

@pytest.mark.asyncio
@respx.mock
async def test_list_models_groq_dynamic():
    respx.get("https://api.groq.com/openai/v1/models").mock(
        return_value=httpx.Response(200, json={"data": [{"id": "llama-3.3-70b"}, {"id": "qwen-2.5-32b"}]}))
    models = await list_models("groq", api_key="k")
    assert "llama-3.3-70b" in models and "qwen-2.5-32b" in models

@pytest.mark.asyncio
async def test_list_models_falls_back_to_static_without_key():
    models = await list_models("gemini", api_key=None)
    assert any("gemini" in m for m in models)


@pytest.mark.asyncio
@respx.mock
async def test_list_models_groq_drops_non_chat_ids():
    respx.get("https://api.groq.com/openai/v1/models").mock(
        return_value=httpx.Response(200, json={"data": [
            {"id": "whisper-large-v3"},
            {"id": "llama-3.3-70b-versatile"},
            {"id": "playai-tts"},
        ]}))
    models = await list_models("groq", api_key="k")
    assert models[0] == "llama-3.3-70b-versatile"
    assert "whisper-large-v3" not in models
    assert "playai-tts" not in models


@pytest.mark.asyncio
@respx.mock
async def test_list_models_gemini_keeps_generate_content_only():
    from athena.gateway.registry import PROVIDERS
    respx.get(PROVIDERS["gemini"]["models_url"]).mock(
        return_value=httpx.Response(200, json={"models": [
            {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]},
            {"name": "models/gemini-2.5-flash", "supportedGenerationMethods": ["generateContent"]},
        ]}))
    models = await list_models("gemini", api_key="k")
    assert models == ["gemini-2.5-flash"]


@pytest.mark.asyncio
@respx.mock
async def test_list_models_openrouter_dynamic():
    respx.get("https://openrouter.ai/api/v1/models").mock(
        return_value=httpx.Response(200, json={"data": [
            {"id": "openai/gpt-4o-mini", "architecture": {"output_modalities": ["text"]}},
            {"id": "black-forest-labs/flux", "architecture": {"output_modalities": ["image"]}},
        ]}))
    models = await list_models("openrouter", api_key="k")
    assert "openai/gpt-4o-mini" in models
    assert "black-forest-labs/flux" not in models
