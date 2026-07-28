"""FastAPI adapter for the personal Agent runtime."""

from __future__ import annotations

import asyncio
import ipaddress
import json
import logging
import secrets
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import uvicorn
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

from personal_agent.agent.actions import ActionExecutionUnknown
from personal_agent.app.api.contracts import (
    ActionCancellationResponse,
    ActionExecutionResponse,
    CancelActionRequest,
    ChatRequest,
    ChatResponse,
    ConfirmActionRequest,
    HealthResponse,
    OneTimeSecretResponse,
)
from personal_agent.app.api.service import ChatService
from personal_agent.app.bootstrap import create_agent_components
from personal_agent.infrastructure.llm.client import (
    ModelNotConfigured,
    ModelProviderError,
)
from personal_agent.infrastructure.llm.settings import Settings
from personal_agent.infrastructure.persistence import PendingActionError
from personal_agent.infrastructure.runtime import (
    KeyedSlidingWindowRateLimiter,
    SlidingWindowRateLimiter,
)
from personal_agent.integrations.mcp import MCPClientError, MCPRemoteToolError

logger = logging.getLogger("personal_agent")

SESSION_COOKIE = "__Host-bandao_agent_session"


def create_app(
    settings: Settings | None = None,
    *,
    model=None,
    knowledge_base=None,
    registration_gateway=None,
) -> FastAPI:
    components = create_agent_components(
        settings,
        model=model,
        knowledge_base=knowledge_base,
        registration_gateway=registration_gateway,
    )
    active_settings = components.settings
    active_knowledge_base = components.knowledge_base
    chat_service = ChatService(components.runtime)
    rate_limiter = SlidingWindowRateLimiter(active_settings.max_requests_per_minute)
    action_rate_limiter = KeyedSlidingWindowRateLimiter(
        active_settings.max_action_confirmations_per_minute
    )
    concurrency_limiter = asyncio.Semaphore(active_settings.max_concurrent_requests)

    app = FastAPI(
        title=f"{components.identity.display_name} Personal Agent",
        version="0.2.0",
        description=(
            f"{components.identity.display_name}的个人 Agent，"
            "以第一人称提供公开资料问答与闲聊服务。"
        ),
    )
    app.state.settings = active_settings
    app.state.knowledge_base = active_knowledge_base
    app.state.knowledge_connectors = components.knowledge_connectors
    app.state.agent_components = components
    app.state.agent_runtime = components.runtime
    app.state.agent_service = chat_service
    app.state.tool_registry = components.tool_registry
    app.state.tool_executor = components.tool_executor

    origins = active_settings.cors_origins
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["Content-Type"],
        )

    @app.middleware("http")
    async def protect_action_responses(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/agent/actions/"):
            _set_no_store_headers(response)
        return response

    @app.get("/api/agent/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        configured = bool(active_settings.api_key_value) or components.injected_model
        return HealthResponse(
            status="configured" if configured else "needs_configuration",
            model_configured=configured,
            model=active_settings.model,
            intent_model=None,
            knowledge_documents=active_knowledge_base.document_count,
            knowledge_chunks=len(active_knowledge_base.chunks),
        )

    @app.get("/api/agent/live")
    async def live() -> dict[str, str]:
        return {"status": "ok"}

    @app.post(
        "/api/agent/actions/{action_id}/confirm",
        response_model=ActionExecutionResponse,
        response_model_exclude_none=True,
    )
    async def confirm_action(
        action_id: str,
        payload: ConfirmActionRequest,
        request: Request,
        response: Response,
    ) -> ActionExecutionResponse:
        _set_no_store_headers(response)
        coordinator = components.action_coordinator
        session_id = request.cookies.get(SESSION_COOKIE)
        if coordinator is None:
            raise HTTPException(
                status_code=503,
                detail={"code": "action_unavailable", "message": "注册能力尚未配置。"},
            )
        if not _valid_session_id(session_id):
            raise HTTPException(
                status_code=403,
                detail={
                    "code": "action_session_required",
                    "message": "请回到刚才的对话中重新发起操作。",
                },
            )
        client_key = _client_key(request)
        if not await action_rate_limiter.allow(client_key):
            raise HTTPException(
                status_code=429,
                detail={"code": "action_rate_limited", "message": "操作过于频繁，请稍后再试。"},
                headers={"Retry-After": "60"},
            )
        try:
            result = await coordinator.confirm(
                action_id=action_id,
                session_id=session_id,
                confirmation_token=payload.confirmation_token,
                confirmation={"password": payload.password},
            )
        except PendingActionError as exc:
            raise _pending_action_http_error(exc) from exc
        except ActionExecutionUnknown as exc:
            raise HTTPException(
                status_code=504,
                detail={"code": exc.code, "message": str(exc)},
            ) from exc
        except MCPRemoteToolError as exc:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "registration_rejected",
                    "message": "注册未完成，请检查用户名后重新发起。",
                },
            ) from exc
        except MCPClientError as exc:
            raise HTTPException(
                status_code=502,
                detail={"code": "mcp_unavailable", "message": "注册服务暂时无法完成操作。"},
            ) from exc
        secret = (
            OneTimeSecretResponse(
                name=result.payload.secret_name,
                value=result.payload.secret_value,
            )
            if result.payload.secret_name and result.payload.secret_value
            else None
        )
        logger.info(
            "action_id=%s tool=bandao_account_registration status=succeeded",
            action_id,
        )
        return ActionExecutionResponse(
            action_id=action_id,
            status="succeeded",
            message=result.payload.message,
            result=result.payload.public_result,
            one_time_secret=secret,
        )

    @app.post(
        "/api/agent/actions/{action_id}/cancel",
        response_model=ActionCancellationResponse,
    )
    async def cancel_action(
        action_id: str,
        payload: CancelActionRequest,
        request: Request,
        response: Response,
    ) -> ActionCancellationResponse:
        _set_no_store_headers(response)
        coordinator = components.action_coordinator
        session_id = request.cookies.get(SESSION_COOKIE)
        if coordinator is None or not _valid_session_id(session_id):
            raise HTTPException(
                status_code=403,
                detail={"code": "action_session_required", "message": "该操作不属于当前对话。"},
            )
        try:
            coordinator.cancel(
                action_id=action_id,
                session_id=session_id,
                confirmation_token=payload.confirmation_token,
            )
        except PendingActionError as exc:
            raise _pending_action_http_error(exc) from exc
        return ActionCancellationResponse(action_id=action_id, status="cancelled")

    @app.post(
        "/api/v1/chat",
        response_model=ChatResponse,
        response_model_exclude_none=True,
        include_in_schema=False,
    )
    @app.post(
        "/api/agent/chat",
        response_model=ChatResponse,
        response_model_exclude_none=True,
    )
    async def chat(
        request_payload: ChatRequest,
        request: Request,
        response: Response,
    ) -> ChatResponse:
        request_id = uuid4().hex
        started_at = perf_counter()
        response.headers["X-Request-ID"] = request_id
        session_id = _session_id(request, response)
        if not await rate_limiter.allow():
            raise HTTPException(
                status_code=429,
                detail={
                    "code": "rate_limited",
                    "message": "请求过于频繁，请稍后再试。",
                    "request_id": request_id,
                },
                headers={"X-Request-ID": request_id, "Retry-After": "60"},
            )

        try:
            await asyncio.wait_for(
                concurrency_limiter.acquire(),
                timeout=active_settings.concurrency_wait_seconds,
            )
        except TimeoutError as exc:
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "agent_busy",
                    "message": "Agent 正在处理其他对话，请稍后再试。",
                    "request_id": request_id,
                },
                headers={"X-Request-ID": request_id, "Retry-After": "2"},
            ) from exc

        try:
            chat_response = await chat_service.chat(
                request_payload,
                request_id=request_id,
                session_id=session_id,
            )
            if chat_response.pending_action is not None:
                _set_no_store_headers(response)
            return chat_response
        except ModelNotConfigured as exc:
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "model_not_configured",
                    "message": str(exc),
                    "request_id": request_id,
                },
                headers={"X-Request-ID": request_id},
            ) from exc
        except ModelProviderError as exc:
            logger.warning(
                "request_id=%s code=%s status_code=%d duration_ms=%d",
                request_id,
                exc.code,
                exc.status_code,
                round((perf_counter() - started_at) * 1000),
            )
            raise HTTPException(
                status_code=exc.status_code,
                detail={
                    "code": exc.code,
                    "message": str(exc),
                    "request_id": request_id,
                },
                headers={"X-Request-ID": request_id},
            ) from exc
        except Exception as exc:
            logger.exception(
                "request_id=%s code=unexpected_error error_type=%s",
                request_id,
                type(exc).__name__,
            )
            raise HTTPException(
                status_code=500,
                detail={
                    "code": "internal_error",
                    "message": "Agent 暂时无法完成回答。",
                    "request_id": request_id,
                },
                headers={"X-Request-ID": request_id},
            ) from exc
        finally:
            concurrency_limiter.release()

    @app.post("/api/agent/chat/stream")
    async def stream_chat(request_payload: ChatRequest, request: Request):
        request_id = uuid4().hex
        started_at = perf_counter()
        if not await rate_limiter.allow():
            raise HTTPException(
                status_code=429,
                detail={
                    "code": "rate_limited",
                    "message": "请求过于频繁，请稍后再试。",
                    "request_id": request_id,
                },
                headers={"X-Request-ID": request_id, "Retry-After": "60"},
            )
        try:
            await asyncio.wait_for(
                concurrency_limiter.acquire(),
                timeout=active_settings.concurrency_wait_seconds,
            )
        except TimeoutError as exc:
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "agent_busy",
                    "message": "Agent 正在处理其他对话，请稍后再试。",
                    "request_id": request_id,
                },
                headers={"X-Request-ID": request_id, "Retry-After": "2"},
            ) from exc

        existing_session = request.cookies.get(SESSION_COOKIE)
        session_id = (
            existing_session if _valid_session_id(existing_session) else secrets.token_urlsafe(32)
        )
        queue: asyncio.Queue[dict[str, object] | None] = asyncio.Queue()

        async def on_text_delta(text: str) -> None:
            if text:
                await queue.put({"type": "delta", "text": text})

        async def run_agent() -> None:
            try:
                result = await chat_service.chat(
                    request_payload,
                    request_id=request_id,
                    session_id=session_id,
                    on_text_delta=on_text_delta,
                )
                await queue.put(
                    {
                        "type": "done",
                        "response": result.model_dump(mode="json", exclude_none=True),
                    }
                )
            except ModelNotConfigured as exc:
                await queue.put(
                    {
                        "type": "error",
                        "code": "model_not_configured",
                        "message": str(exc),
                        "request_id": request_id,
                    }
                )
            except ModelProviderError as exc:
                logger.warning(
                    "request_id=%s code=%s status_code=%d duration_ms=%d",
                    request_id,
                    exc.code,
                    exc.status_code,
                    round((perf_counter() - started_at) * 1000),
                )
                await queue.put(
                    {
                        "type": "error",
                        "code": exc.code,
                        "message": str(exc),
                        "request_id": request_id,
                    }
                )
            except Exception as exc:
                logger.exception(
                    "request_id=%s code=unexpected_stream_error error_type=%s",
                    request_id,
                    type(exc).__name__,
                )
                await queue.put(
                    {
                        "type": "error",
                        "code": "internal_error",
                        "message": "Agent 暂时无法完成回答。",
                        "request_id": request_id,
                    }
                )
            finally:
                concurrency_limiter.release()
                await queue.put(None)

        async def events():
            task = asyncio.create_task(run_agent())
            try:
                while True:
                    event = await queue.get()
                    if event is None:
                        break
                    yield json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"
            finally:
                if not task.done():
                    task.cancel()
                await asyncio.gather(task, return_exceptions=True)

        streaming_response = StreamingResponse(
            events(),
            media_type="application/x-ndjson",
            headers={
                "X-Request-ID": request_id,
                "X-Accel-Buffering": "no",
                "Cache-Control": "no-store, no-transform",
            },
        )
        if not _valid_session_id(existing_session):
            streaming_response.set_cookie(
                SESSION_COOKIE,
                session_id,
                httponly=True,
                secure=True,
                samesite="strict",
                max_age=86_400,
                path="/",
            )
        return streaming_response

    web_dir = Path(active_settings.web_dir)
    if web_dir.exists():
        app.mount("/", StaticFiles(directory=str(web_dir), html=True), name="web")
    return app


def _session_id(request: Request, response: Response) -> str:
    existing = request.cookies.get(SESSION_COOKIE)
    if _valid_session_id(existing):
        return existing
    session_id = secrets.token_urlsafe(32)
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        httponly=True,
        secure=True,
        samesite="strict",
        max_age=86_400,
        path="/",
    )
    return session_id


def _valid_session_id(value: str | None) -> bool:
    return isinstance(value, str) and 32 <= len(value) <= 128


def _set_no_store_headers(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Referrer-Policy"] = "no-referrer"


def _client_key(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    if peer in {"127.0.0.1", "::1"}:
        forwarded = request.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
        try:
            return str(ipaddress.ip_address(forwarded))
        except ValueError:
            pass
    return peer


def _pending_action_http_error(error: PendingActionError) -> HTTPException:
    status = {
        "pending_action_not_found": 404,
        "pending_action_forbidden": 403,
        "pending_action_expired": 410,
        "pending_action_consumed": 409,
    }.get(error.code, 400)
    messages = {
        "pending_action_not_found": "待确认操作不存在。",
        "pending_action_forbidden": "该操作不属于当前对话。",
        "pending_action_expired": "该操作已过期，请重新发起。",
        "pending_action_consumed": "该操作已处理，不能重复执行。",
    }
    return HTTPException(
        status_code=status,
        detail={"code": error.code, "message": messages.get(error.code, "无法处理该操作。")},
    )


app = create_app()


def main() -> None:
    """Start the API process from the console entry point."""

    import argparse

    parser = argparse.ArgumentParser(description="Run the personal Agent API.")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run(
        "personal_agent.app.api.server:app",
        host=args.host,
        port=args.port,
        reload=False,
    )
