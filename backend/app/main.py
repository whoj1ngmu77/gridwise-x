"""GridWise-X API (Phase 8).

REST:       GET /health · GET /api/methods · GET /api/run?method=&sigma=&seed=&grid_kw=
WebSocket:  /ws/run  — send one JSON request, receive "meta", one "frame" per 5-min step
            (real engine state + that step's agent log), then "done" with the results.
"""

import asyncio

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ValidationError

from app.live import DEFAULT_METHOD, METHODS, build_run

SIGMAS = [0.0, 0.1, 0.2, 0.3, 0.4]

app = FastAPI(title="GridWise-X API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class RunRequest(BaseModel):
    method: str = DEFAULT_METHOD
    sigma: float = Field(0.2, ge=0.0, le=0.6)
    seed: int = Field(0, ge=0, le=100_000)
    grid_kw: float = Field(20.0, ge=5.0, le=100.0)
    steps_per_s: float = Field(8.0, gt=0.0, le=1000.0)  # playback speed


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": "0.1.0"}


@app.get("/api/methods")
def methods() -> dict:
    return {"methods": METHODS, "default": DEFAULT_METHOD, "sigmas": SIGMAS}


@app.get("/api/run")
async def run(
    method: str = DEFAULT_METHOD,
    sigma: float = Query(0.2, ge=0.0, le=0.6),
    seed: int = Query(0, ge=0, le=100_000),
    grid_kw: float = Query(20.0, ge=5.0, le=100.0),
) -> dict:
    if method not in METHODS:
        raise HTTPException(422, f"unknown method {method!r}; choose from {METHODS}")
    return await run_in_threadpool(build_run, method, sigma, seed, grid_kw)


@app.websocket("/ws/run")
async def ws_run(ws: WebSocket) -> None:
    await ws.accept()
    try:
        try:
            req = RunRequest.model_validate(await ws.receive_json())
            if req.method not in METHODS:
                raise ValueError(f"unknown method {req.method!r}")
        except (ValidationError, ValueError) as err:
            await ws.send_json({"type": "error", "detail": str(err)})
            await ws.close()
            return
        data = await run_in_threadpool(build_run, req.method, req.sigma, req.seed, req.grid_kw)
        await ws.send_json(
            {"type": "meta", "meta": data["meta"], "evs": data["evs"],
             "prediction": data["prediction"]}
        )  # fmt: skip
        for frame in data["frames"]:
            await ws.send_json({"type": "frame", **frame})
            await asyncio.sleep(1 / req.steps_per_s)
        await ws.send_json(
            {"type": "done", "outcomes": data["outcomes"], "metrics": data["metrics"],
             "actual_departure_h": data["actual_departure_h"]}
        )  # fmt: skip
        await ws.close()
    except WebSocketDisconnect:
        return
