from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Header, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from .runs import router, public_router
from .skills import router as skills_router
from .keys import set_key, get_key, list_keys, delete_key
from .auth import require_auth
from ..gateway.registry import list_providers, list_models, pick_chat_model, PROVIDERS
from ..db import execute
from ..config import settings
from ..log import get_logger

log = get_logger(__name__)


async def reconcile_stale_runs():
    """Fire-and-forget runs are lost on restart; mark long-stuck 'running' rows failed so the
    UI doesn't show perpetual spinners. Guarded so a down DB never blocks API startup."""
    try:
        await execute("update research_runs set status='failed', completed_at=now() "
                      "where status='running' and created_at < now() - interval '20 minutes'")
    except Exception:
        pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    prod = settings.athena_env != "dev"
    # Fail loud rather than silently using an ephemeral key that orphans the vault on restart.
    if not settings.athena_secret:
        if prod:
            raise RuntimeError(
                "ATHENA_SECRET must be set when ATHENA_ENV != 'dev' — without it the API-key vault "
                "is encrypted under an ephemeral local key that is lost on restart.")
        log.warning("ATHENA_SECRET is unset — using an ephemeral local key file (dev only). "
                    "Set ATHENA_SECRET before any non-localhost deploy.")
    else:
        # validate it's a usable Fernet key NOW, not on the first vault op (which would 500 at runtime)
        try:
            from cryptography.fernet import Fernet
            Fernet(settings.athena_secret.encode())
        except Exception as e:
            raise RuntimeError(f"ATHENA_SECRET is not a valid Fernet key: {e}")
    # auth: warn on localhost, but make it fatal in prod so an operator can't silently ship open.
    if not settings.athena_api_token:
        if prod:
            raise RuntimeError(
                "ATHENA_API_TOKEN must be set when ATHENA_ENV != 'dev' — otherwise the API is fully "
                "unauthenticated. Set it before exposing the API to a network.")
        log.warning("ATHENA_API_TOKEN is unset — the API is UNAUTHENTICATED. Fine for localhost; "
                    "set it before exposing the API to a network.")
    if prod and "*" in settings.cors_origins_list:
        raise RuntimeError("ATHENA_CORS_ORIGINS must not be '*' when ATHENA_ENV != 'dev'.")
    await reconcile_stale_runs()
    yield
    from ..db import close_pool
    await close_pool()


app = FastAPI(title="ATHENA API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins_list,
                   allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    # Return JSON (with CORS headers from the middleware) so the UI can tell "database down"
    # apart from "backend process is not running".
    log.exception("unhandled error on %s", request.url.path)
    msg = str(exc).lower()
    if any(s in msg for s in ("connect", "database", "refused", "unavailable")):
        return JSONResponse(status_code=503, content={
            "detail": "Database unavailable — start Postgres so API keys and research runs can be saved."})
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})
app.include_router(router)
app.include_router(public_router)
app.include_router(skills_router)   # /api/rerank + /api/verify — engine skills for the ADK agent

@app.get("/api/providers", dependencies=[Depends(require_auth)])
def providers(): return {"providers": list_providers()}

@app.get("/api/providers/{provider}/models", dependencies=[Depends(require_auth)])
async def models(provider: str, x_provider_key: str | None = Header(None, alias="X-Provider-Key")):
    if provider not in PROVIDERS:
        raise HTTPException(status_code=404, detail=f"Unknown provider '{provider}'")
    key = x_provider_key
    if not key:
        # Vault/DB outages must not 500 model listing — the UI still needs static defaults so the
        # user can pick Groq/Gemini/OpenRouter. Research start will surface a missing-key error.
        try:
            key = await get_key(provider)   # key via header, never the URL query string
        except Exception:
            log.warning("key vault unavailable while listing models for '%s'", provider)
            key = None
    return {"models": await list_models(provider, key)}

@app.get("/api/health")
async def health():
    from ..db import fetch
    db_ok = True
    try:
        await fetch("select 1")
    except Exception:
        db_ok = False
    return {"ok": True, "db": db_ok}

class KeyBody(BaseModel):
    api_key: str

def _vault_unavailable() -> HTTPException:
    return HTTPException(status_code=503,
                         detail="API key vault is unavailable — is the database running?")

@app.get("/api/keys", dependencies=[Depends(require_auth)])
async def get_keys():
    try:
        return {"keys": await list_keys()}
    except HTTPException:
        raise
    except Exception:
        raise _vault_unavailable()

@app.put("/api/keys/{provider}", dependencies=[Depends(require_auth)])
async def put_key(provider: str, body: KeyBody):
    if not (body.api_key or "").strip():
        raise HTTPException(status_code=400, detail="API key cannot be empty.")
    try:
        await set_key(provider, body.api_key)
    except HTTPException:
        raise
    except Exception:
        raise _vault_unavailable()
    return {"ok": True, "provider": provider}

@app.delete("/api/keys/{provider}", dependencies=[Depends(require_auth)])
async def remove_key(provider: str):
    try:
        await delete_key(provider)
    except HTTPException:
        raise
    except Exception:
        raise _vault_unavailable()
    return {"ok": True}

@app.post("/api/keys/{provider}/test", dependencies=[Depends(require_auth)])
async def test_key(provider: str):
    from .keys import get_key
    from ..gateway.registry import list_models
    from ..gateway.llm import complete
    if provider not in PROVIDERS and provider not in ("tavily", "serper"):
        return {"ok": False, "message": f"Unknown provider '{provider}'."}
    try:
        key = await get_key(provider)
    except Exception:
        return {"ok": False, "message": "API key vault is unavailable — is the database running?"}
    if provider in ("tavily", "serper"):
        return {"ok": bool(key), "message": "Key saved." if key else "No key saved."}
    if not key and provider != "ollama":
        return {"ok": False, "message": "No key saved for this provider."}
    try:
        models = await list_models(provider, key)
        model = pick_chat_model(provider, models)
        if not model:
            return {"ok": False, "message": "No models available for this provider."}
        await complete(provider, model, [{"role": "user", "content": "hi"}], key, max_tokens=1, timeout=20)
        return {"ok": True, "message": f"Key valid ({model})."}
    except Exception as e:
        from ..gateway.llm import redact_keys
        msg = str(e).lower()
        if "invalid" in msg or "401" in msg or "unauthorized" in msg:
            return {"ok": False, "message": "Invalid API key."}
        if "rate" in msg or "429" in msg:
            return {"ok": True, "message": "Key works (rate-limited right now)."}
        return {"ok": False, "message": redact_keys(f"Test failed: {str(e)[:120]}")}
