"""Read-only quotes over an atomically refreshed, outcome-free arrival history."""
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
import pickle
from queue import Empty, LifoQueue
import re
import sys
from threading import Lock
from time import perf_counter
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import numpy as np
import pandas as pd
import psycopg
from psycopg.rows import dict_row
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "estimator"))
from features import DOMAINS, HISTORY, NUM  # noqa: E402

LOG = logging.getLogger("uvicorn.error")
BUNDLE = Path("/models/bundle.pkl")
RECEIPT = ROOT / "evidence/refit.json"
LOOKUPS = [(ROOT / f"warehouse/live_{key}.sql").read_text() for key in ("zone", "merchant")]
IST = timezone(timedelta(hours=5, minutes=30))
CFG = json.loads((ROOT / "protocol.json").read_text())
START = datetime.fromisoformat(CFG["day_zero_ist"]).replace(tzinfo=IST)
CUTOFF = START + timedelta(days=CFG["dev_days"])
REPLAY_END = START + timedelta(days=CFG["end_day"])
SUPPORT = json.loads((ROOT / "review/support.json").read_text())
LOCAL = ZoneInfo("Asia/Kolkata")
PREDICT_LOCK = Lock()


class Quote(BaseModel):
    """Snapshot at acceptance. Use null for unobserved conditions or rider data."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    accepted_at: AwareDatetime = Field(description="ISO 8601 timestamp with explicit UTC offset")
    zone: int = Field(strict=True, ge=0, le=11)
    merchant_id: int = Field(strict=True, ge=0, le=2147483647)
    distance_km: float = Field(strict=True, gt=0, le=100, multiple_of=.01)
    prep_minutes: float | None = Field(default=None, strict=True, gt=0, le=240, multiple_of=.01)
    weather: Literal["dry", "rain", "storm"] | None = None
    traffic: Literal["light", "steady", "heavy", "gridlock"] | None = None
    rating: float | None = Field(default=None, strict=True, ge=1, le=5, multiple_of=.01)
    active_orders: int | None = Field(default=None, strict=True, ge=0, le=10)
    vehicle: Literal["cycle", "motorbike", "car"] | None = None

    @field_validator("accepted_at", mode="before")
    @classmethod
    def timestamp(cls, value):
        if not isinstance(value, str) or "T" not in value:
            raise ValueError("Use an ISO timestamp with T and an explicit UTC offset")
        return value

    @model_validator(mode="after")
    def coherent_snapshot(self):
        if (self.vehicle is None) != (self.active_orders is None):
            raise ValueError("Provide both vehicle and active_orders or neither")
        if self.vehicle is None and self.rating is not None:
            raise ValueError("A rating requires a rider assignment")
        if not 1678 <= self.accepted_at.year <= 2261:
            raise ValueError("Quote is outside the supported timestamp range")
        return self


class History(BaseModel):
    complete_before: AwareDatetime
    arrivals_15: int
    arrivals_60: int
    recent_prep: float | None
    busy_share: float | None
    usual_prep: float | None
    merchant_volume: int


class Scenario(BaseModel):
    field: Literal["distance_km", "prep_minutes", "active_orders"]
    value: int | float
    change_minutes: float


class Estimate(BaseModel):
    predicted_delivery_minutes: float = Field(gt=0)
    model_version: str
    warnings: list[str]
    history: History
    scenarios: list[Scenario] = Field(default_factory=list, description="One input changed per comparison")
    outside_fit_range: dict[str, tuple[float, float]] = Field(
        description="Training [minimum, maximum] for each observed input outside its fitted range.")


def outside_fit_range(values):
    """Diagnostic only. Do not impute, clip or change the frozen features."""
    return {key: bounds for key, bounds in SUPPORT["limits"].items()
            if values[key] is not None and not bounds[0] <= float(values[key]) <= bounds[1]}


def load_model():
    """Trust only the bundle whose exact bytes match the packaged refit receipt."""
    receipt = json.loads(RECEIPT.read_text())
    if (SUPPORT["input_sha256"] != receipt["input_sha256"]
            or SUPPORT["eligible_rows"] != receipt["counts"]["train"]):
        raise ValueError("Mismatched development profile")
    version = receipt["sha256"]
    payload = BUNDLE.read_bytes()
    if hashlib.sha256(payload).hexdigest() != version:
        raise ValueError("Unexpected bundle digest")
    return pickle.loads(payload), version


@asynccontextmanager
async def lifespan(app):
    app.state.sha = os.environ.get("COMMIT_SHA", "")
    app.state.bundle = app.state.version = None
    try:
        if not re.fullmatch("[0-9a-f]{40}", app.state.sha):
            raise ValueError("Missing commit SHA")
        app.state.bundle, app.state.version = load_model()
    except Exception as exc:
        LOG.error("startup unavailable reason=%s", type(exc).__name__)
    # Each slot is a lazy connection, leased to only one request at a time.
    slots = app.state.slots = LifoQueue(maxsize=8)
    for _ in range(slots.maxsize):
        slots.put_nowait(None)
    try:
        yield
    finally:
        while not slots.empty():
            conn = slots.get_nowait()
            if conn is not None:
                conn.close()


app = FastAPI(title="Delivery time in minutes", lifespan=lifespan,
              description="Synthetic replay. Check /health for the current arrival watermark.")
app.mount("/ui", StaticFiles(directory=ROOT / "ui"), name="ui")


class QuoteLimit:
    """Cap the actual body before JSON parsing, including streamed requests."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return
            if len(body) + len(msg["body"]) > 16384:
                return await JSONResponse({"detail": "Quote exceeds 16 KiB"}, 413)(scope, receive, send)
            body.extend(msg["body"])
            if not msg.get("more_body"):
                break

        sent = False

        async def bounded():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, bounded, send)


app.add_middleware(QuoteLimit)


@app.get("/", include_in_schema=False)
def reviewer():
    return FileResponse(ROOT / "ui/index.html", headers={
        "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'",
        "Cache-Control": "no-store",
    })


@app.get("/evaluation")
def evaluation():
    """Published aggregate evidence for display. No per-order outcomes."""
    score = json.loads((ROOT / "evidence/score.json").read_text())
    confirm = json.loads((ROOT / "evidence/confirm.json").read_text())
    return {"score": {key: score[key] for key in ("ordinary", "festival", "overall", "daily")},
            "drivers": confirm["permutation_mae_increase"],
            "festival": [day - CFG["dev_days"] for day in CFG["festival_half_open_days"]]}


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    # Avoid echoing submitted fields and non-serializable numbers in error responses.
    LOG.info("request rejected status=422")
    return JSONResponse(status_code=422, content={
        "detail": [{"loc": ["body"] if err["type"] == "extra_forbidden" else err["loc"],
                    "msg": err["msg"]} for err in exc.errors()[:10]]
    })


@contextmanager
def reader_transaction():
    slots = app.state.slots
    try:
        conn = slots.get(timeout=1)
    except Empty:
        raise RuntimeError("Reader capacity exhausted") from None
    try:
        if conn is None or conn.closed:
            conn = psycopg.connect(connect_timeout=3, row_factory=dict_row, autocommit=True)
        with conn.transaction():
            yield conn
    except BaseException:
        if conn is not None:
            conn.close()
            conn = None
        raise
    finally:
        slots.put_nowait(conn)


def history(quote):
    try:
        with reader_transaction() as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            conn.execute("SET LOCAL TIME ZONE 'UTC'")
            conn.execute("SET LOCAL statement_timeout = '3s'")
            conn.execute("SET LOCAL search_path TO pg_catalog, serving, pg_temp")
            clock = conn.execute("SELECT complete_before FROM serving.clock").fetchone()
            if not clock or clock["complete_before"] < REPLAY_END:
                raise RuntimeError("History not published")
            if quote is None:
                row = conn.execute("SELECT zone, merchant_id, accepted_at, prep_minutes, traffic "
                                   "FROM orders LIMIT 1").fetchone()
                if row is None:
                    raise RuntimeError("Empty history")
                return clock
            params = {"at": quote.accepted_at, "zone": quote.zone, "merchant_id": quote.merchant_id}
            values = {}
            for query in LOOKUPS:
                values.update(conn.execute(query, params).fetchone())
            return {**clock, **values}
    except (psycopg.Error, RuntimeError) as exc:
        LOG.error("history unavailable reason=%s", type(exc).__name__)
        raise HTTPException(503, "History unavailable. Check database readiness and permissions.") from None


@app.get("/version", responses={503: {"description": "Model or commit unavailable"}})
def version():
    """Identify this checkout and verified model bundle."""
    if app.state.bundle is None:
        raise HTTPException(503, "Model unavailable. Check commit SHA and refit digest.")
    return {"commit_sha": app.state.sha, "model_version": app.state.version}


@app.get("/health", responses={503: {"description": "Model or database unavailable"}})
def health():
    """Check model readiness and read access to nonempty history."""
    version()
    return {"status": "ok", "history_cutoff": history(None)["complete_before"], "model_cutoff": CUTOFF}


def encode(inputs):
    """Scalar equivalent of features.matrix(..., 'all') for validated snapshots."""
    local = inputs["accepted_at"].astimezone(LOCAL)
    row = {key: inputs[key] for key in NUM}
    for key, values in DOMAINS.items():
        row.update({f"{key}_{v}": float(inputs[key] == v) for v in values})
    row.update({f"zone_{z}": float(inputs["zone"] == z) for z in range(12)})
    row.update(hour=local.hour, weekday=local.weekday(), weekend=int(local.weekday() >= 5),
               peak=int(local.hour in (12, 13, 14, 18, 19, 20, 21)))
    row.update({key: inputs[key] for key in HISTORY})
    return row


def infer(bundle, inputs, explain):
    row = encode(inputs)
    if bundle["features"] != "all" or list(row) != bundle["columns"]:
        raise ValueError("Serving feature drift")
    variants = []
    if explain:
        for key, step in (("distance_km", 1), ("prep_minutes", 5), ("active_orders", 1)):
            if inputs[key] is not None:
                value = round(inputs[key]-step, 2)
                if value >= SUPPORT["limits"][key][0]:
                    variants.append((key, value))
    rows = [row] + [{**row, key: value} for key, value in variants]
    frame = pd.DataFrame(rows, dtype=float)
    # Avoid interleaving many tiny tree calls across request threads on a single CPU worker.
    with PREDICT_LOCK:
        times = bundle["tree"].predict(frame).clip(.01)
    if len(times) != len(rows) or not np.isfinite(times).all():
        raise ValueError("Invalid estimate")
    return float(times[0]), [Scenario(field=k, value=v, change_minutes=float(t-times[0]))
                             for (k, v), t in zip(variants, times[1:], strict=True)]


@app.post("/predict", response_model_exclude_unset=True,
          responses={413: {"description": "Quote exceeds 16 KiB"},
                     503: {"description": "Model, inference or database unavailable"}})
def predict(quote: Quote, explain: bool = False) -> Estimate:
    """Minutes from acceptance to handoff. Historical replay uses in-sample model weights.
    Quotes after the arrival watermark have incomplete history. No requests are persisted.
    Optional scenarios measure model sensitivity at the same snapshot. Stale or out-of-range
    quotes return no scenarios.
    """
    start = perf_counter()
    version()
    prior = history(quote)
    fields = quote.model_dump()
    missing = sum(value is None for value in fields.values())
    warnings = []
    if quote.accepted_at > prior["complete_before"]:
        warnings.append("stale_history")
    elif quote.accepted_at < CUTOFF:
        warnings.append("historical_replay")
        if quote.accepted_at < START + timedelta(days=7):
            warnings.append("incomplete_lookback")
    elif quote.accepted_at >= REPLAY_END:
        warnings.append("outside_evaluation")
    day = (quote.accepted_at - START).days
    begin, end = CFG["festival_half_open_days"]
    if begin <= day < end:
        warnings.append("festival_shift")
    if missing:
        warnings.append("missing_snapshots")
    if not prior["arrivals_60"]:
        warnings.append("cold_zone")
    if not prior["merchant_volume"]:
        warnings.append("cold_merchant")
    try:
        inputs = {**fields, **{k: v for k, v in prior.items() if k != "complete_before"}}
        outside = outside_fit_range(inputs)
        if outside:
            warnings.append("outside_fit_range")
        minutes, scenarios = infer(app.state.bundle, inputs, explain and not outside and "stale_history" not in warnings)
    except Exception as exc:
        LOG.error("inference unavailable reason=%s", type(exc).__name__)
        raise HTTPException(503, "Inference unavailable. Check model and feature compatibility.") from None
    LOG.info("quote model=%s minutes=%.2f missing=%d warnings=%s elapsed_ms=%.2f",
             app.state.version, minutes, missing, warnings, 1000 * (perf_counter() - start))
    return Estimate(predicted_delivery_minutes=minutes, model_version=app.state.version, warnings=warnings,
                    history=History(**prior), outside_fit_range=outside,
                    **({"scenarios": scenarios} if explain else {}))
