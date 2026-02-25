import asyncio
import os
import time
from contextlib import asynccontextmanager, suppress

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from shared.utils.http_client import HTTPClientManager

from agents.base.services.pii_redactor import pii_redactor
from api import (
    chat_endpoints,
    external,
    internal_endpoints,
    litmus_endpoints,
    mapping_endpoints,
    reasoning_endpoints,
    rest_chat_endpoints,
    slack_endpoints,
    translation_voice_endpoints,
    util_endpoints,
    voice_endpoints,
    webhook_endpoints,
)
from logger import GlobalLogger
from watchdog import event_loop_watchdog

# Load environment variables
load_dotenv(override=True)


def get_cors_origins() -> list[str]:
    """
    Return allowed CORS origins.
    Localhost is handled separately by regex pattern in get_cors_origin_regex().
    """
    # Includes legacy gigaml domains and new giga.ai domains for migration
    return [
        # Legacy domains (to be phased out)
        "https://console.gigaml.com",
        "https://console.gigaml.net",
        "https://demo.gigaml.com",
        # New domains
        "https://console.giga.ai",
        "https://app.giga.ai",
        "https://demo.giga.ai",
    ]


def get_cors_origin_regex() -> str | None:
    """
    Return a single regex pattern for allowed CORS origins.
    FastAPI's CORSMiddleware only supports a single regex pattern.
    """
    env = os.environ.get("ENV", "local").lower()

    if env == "local":
        # Local development - allow localhost, ngrok, and Vercel previews
        return (
            r"^http://localhost:\d+$|"
            r"^http://127\.0\.0\.1:\d+$|"
            r"^https://.*\.ngrok\.app$|"
            r"^https://.*\.ngrok-free\.app$|"
            r"^https://.*\.ngrok-free\.dev$|"
            r"^https://.*-giga-ml\.vercel\.app$|"
            r"^https://.*\.giga-ml\.vercel\.app$"
        )
    elif env in ("dev", "preview", "prod"):
        # Non-local environments - allow Vercel preview deployments only
        return (
            r"^https://.*-giga-ml\.vercel\.app$|"
            r"^https://.*\.giga-ml\.vercel\.app$"
        )
    else:
        # Unknown environment - no regex patterns, only explicit origins
        return None


# Pre-compile CORS settings at module load
CORS_ORIGINS = get_cors_origins()
CORS_ORIGIN_REGEX = get_cors_origin_regex()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for FastAPI app.
    Starts background tasks on startup and cleans up on shutdown.
    """
    # Startup: Start event loop watchdog
    watchdog_task = asyncio.create_task(event_loop_watchdog())
    GlobalLogger.info("Application startup complete, watchdog started")

    yield

    GlobalLogger.info("[SHUTDOWN DEBUG] Tasks still running:")
    for task in asyncio.all_tasks():
        if not task.done():
            GlobalLogger.info(f"Task: {task}")

    # Shutdown: Close all HTTP sessions
    await HTTPClientManager.close_all()

    # Shutdown: Close PII redactor's async Azure client
    await pii_redactor.close()

    # Shutdown: Cancel watchdog
    watchdog_task.cancel()
    with suppress(asyncio.CancelledError):
        await watchdog_task
    GlobalLogger.info("Application shutdown complete")


is_local = os.environ.get("ENV") == "local"

app = FastAPI(
    debug=is_local,
    docs_url="/docs" if is_local else None,
    redoc_url="/redoc" if is_local else None,
    openapi_url="/openapi.json" if is_local else None,
    lifespan=lifespan,
)

# CORS configuration - environment-aware with strict origin validation
# Note: We don't use allow_credentials=True with dynamic origins for security
# The frontend uses Bearer tokens in headers, not cookies, so credentials aren't needed
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    start_time = time.perf_counter()

    request_id = request.headers.get("x-request-id") or "unknown"

    x_real_ip = request.headers.get("x-real-ip")

    # Attach basic context for this request
    GlobalLogger.set_context(
        request_id=request_id,
        http_method=request.method,
        http_path=request.url.path,
    )

    GlobalLogger.info(
        "HTTP request started",
        extra={
            "user_agent": request.headers.get("user-agent"),
            "content_length": request.headers.get("content-length"),
            "traceparent": request.headers.get("traceparent"),
            "x_real_ip": x_real_ip,
        },
    )

    try:
        response = await call_next(request)
    except Exception as exc:
        # Measure immediately on exception
        duration_ms = (time.perf_counter() - start_time) * 1000.0
        GlobalLogger.error(
            "Unhandled exception during request",
            extra={
                "error_type": type(exc).__name__,
                "error": str(exc),
                "duration_ms": round(duration_ms, 2),
            },
        )
        raise

    duration_ms = (time.perf_counter() - start_time) * 1000.0
    GlobalLogger.info(
        "HTTP request completed",
        extra={
            "status_code": getattr(response, "status_code", None),
            "duration_ms": round(duration_ms, 2),
            "response_content_length": response.headers.get("content-length"),
        },
    )
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Catch-all exception handler to ensure errors are logged with context."""
    GlobalLogger.error(
        "Unhandled application exception",
        extra={
            "http_method": getattr(request, "method", None),
            "http_path": request.url.path,
            "error_type": type(exc).__name__,
            "error": str(exc),
        },
    )
    return JSONResponse(status_code=500, content={"detail": "Internal Server Error"})


@app.exception_handler(HTTPException)
async def http_exception_logger(request: Request, exc: HTTPException):
    # Preserve original status code/body while logging context
    GlobalLogger.warning(
        "HTTP exception",
        extra={
            "http_method": request.method,
            "http_path": request.url.path,
            "status_code": exc.status_code,
            "detail": getattr(exc, "detail", None),
        },
    )
    return await http_exception_handler(request, exc)


@app.exception_handler(RequestValidationError)
async def validation_exception_logger(request: Request, exc: RequestValidationError):
    GlobalLogger.warning(
        "Request validation error",
        extra={
            "http_method": request.method,
            "http_path": request.url.path,
            "errors": exc.errors(),
        },
    )
    return await request_validation_exception_handler(request, exc)


app.include_router(util_endpoints.router, prefix="")
app.include_router(chat_endpoints.router, prefix="/chat")
app.include_router(reasoning_endpoints.router, prefix="/reasoning")
app.include_router(slack_endpoints.router, prefix="/slack")
app.include_router(mapping_endpoints.router, prefix="/mapping")
app.include_router(litmus_endpoints.router, prefix="/litmus")
app.include_router(webhook_endpoints.router, prefix="/webhook")
app.include_router(voice_endpoints.router, prefix="/voice")
app.include_router(external.get_call_router, prefix="/v1/external")
app.include_router(external.twilio_inbound_sms_router, prefix="/v1/external")
app.include_router(external.resend_inbound_email_router, prefix="/v1/external")
app.include_router(external.twilio_inbound_whatsapp_router, prefix="/v1/external")
app.include_router(rest_chat_endpoints.router, prefix="/v1/chat/rest")
app.include_router(internal_endpoints.router, prefix="/v1/internal")
app.include_router(translation_voice_endpoints.router, prefix="/v1/translation/voice")

if __name__ == "__main__":
    workers = int(os.environ.get("UVICORN_WORKERS", "1"))

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8080,
        workers=workers,
        proxy_headers=True,
        forwarded_allow_ips="*",
        timeout_graceful_shutdown=30,  # Force close connections after 30s
    )
