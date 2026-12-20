"""Ziyada API. One process for the prototype: HTTP, WebSocket, and the timer worker."""

from __future__ import annotations

import asyncio
import os
import threading
import time
import traceback
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .db import session_scope
from .domain.money import DomainError, money
from .http import router
from .hub import hub
from .seed import ensure
from .trade import tick

_stop = threading.Event()


def _worker() -> None:
    while not _stop.is_set():
        try:
            with session_scope() as session:
                tick(session)
        except Exception:
            traceback.print_exc()
        _stop.wait(0.5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    with session_scope() as session:
        ensure(session)
    hub.loop = asyncio.get_running_loop()
    thread = None
    if os.environ.get("ZIYADA_DISABLE_WORKER") != "1":
        thread = threading.Thread(target=_worker, name="ziyada-worker", daemon=True)
        thread.start()
    yield
    _stop.set()


app = FastAPI(title="Ziyada", version="0.1.0", lifespan=lifespan)
_origins = ["http://localhost:3000", "http://127.0.0.1:3000"]
_origins.extend(origin.strip() for origin in os.environ.get("ZIYADA_CORS_ORIGINS", "").split(",") if origin.strip())
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_origin_regex=r"https://.*\.(netlify\.app|onrender\.com)",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


@app.middleware("http")
async def server_time(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Server-Time"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    return response


@app.exception_handler(DomainError)
def domain_error(_request: Request, exc: DomainError):
    body = {"type": "about:blank", "title": exc.code, "status": exc.status, "code": exc.code, "detail": exc.code}
    if "minNext" in exc.extra:
        body["minNext"] = money(int(exc.extra["minNext"]))
    if "headroom" in exc.extra:
        body["headroom"] = money(int(exc.extra["headroom"]))
    if "checks" in exc.extra:
        body["checks"] = exc.extra["checks"]
    return JSONResponse(status_code=exc.status, content=body)


@app.get("/health")
def health():
    return {"ok": True, "service": "ziyada"}


@app.websocket("/ws/v1")
async def websocket(socket: WebSocket):
    await socket.accept()
    hub.loop = asyncio.get_running_loop()
    pumps: list[asyncio.Task] = []
    subscribed: list[tuple[str, asyncio.Queue]] = []

    async def pump(queue: asyncio.Queue):
        while True:
            message = await queue.get()
            await socket.send_json(message)

    try:
        while True:
            incoming = await socket.receive_json()
            kind = incoming.get("type")
            if kind == "subscribe":
                channel = incoming["channel"]
                queue = hub.subscribe(channel)
                subscribed.append((channel, queue))
                pumps.append(asyncio.create_task(pump(queue)))
                await socket.send_json({"type": "subscribed", "channel": channel, "serverTime": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
            elif kind == "unsubscribe":
                channel = incoming.get("channel")
                for item in list(subscribed):
                    if item[0] == channel:
                        hub.unsubscribe(channel, item[1])
                        subscribed.remove(item)
            elif kind == "pong":
                continue
    except WebSocketDisconnect:
        pass
    finally:
        for channel, queue in subscribed:
            hub.unsubscribe(channel, queue)
        for task in pumps:
            task.cancel()
