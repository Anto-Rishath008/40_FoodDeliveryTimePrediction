"""Local, synthetic-only append batches for the quote projection. No labels or HTTP writes."""
from datetime import timezone
import hashlib
import sys

import psycopg
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from typing import Literal


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    order_id: int = Field(gt=0, le=9223372036854775807)
    accepted_at: AwareDatetime
    zone: int = Field(ge=0, le=11)
    merchant_id: int = Field(ge=0, le=2147483647)
    prep_minutes: float | None = Field(gt=0, le=240, multiple_of=.01)
    traffic: Literal["light", "steady", "heavy", "gridlock"] | None

    @field_validator("accepted_at")
    @classmethod
    def supported(cls, value):
        if not 2025 <= value.year <= 2261:
            raise ValueError("Outside supported time range")
        return value.astimezone(timezone.utc)


class Batch(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    complete_before: AwareDatetime
    events: list[Event] = Field(min_length=1, max_length=10000)

    @model_validator(mode="after")
    def validate_window(self):
        if not 2025 <= self.complete_before.year <= 2261:
            raise ValueError("Unsupported watermark")
        if len({e.order_id for e in self.events}) != len(self.events):
            raise ValueError("Duplicate event")
        if any(e.accepted_at >= self.complete_before for e in self.events):
            raise ValueError("Incomplete event window")
        return self


def apply_batch(conn, batch):
    fingerprint = hashlib.sha256(batch.model_dump_json().encode()).hexdigest()
    # Serialize writers on the watermark. Plain repeatable-read SELECTs stay nonblocking.
    conn.execute("SET LOCAL lock_timeout='5s'")
    previous, prior_hash, ready = conn.execute(
        "SELECT complete_before, last_batch, to_regclass('serving.base') IS NOT NULL "
        "FROM serving.clock FOR UPDATE").fetchone()
    if not ready:
        raise ValueError("Legacy publication. Rebuild before appending.")
    if fingerprint == prior_hash:
        return "already applied"
    if batch.complete_before <= previous or min(e.accepted_at for e in batch.events) < previous:
        raise ValueError("Late event or non-advancing watermark")
    # Both historical keys and previously appended keys are immutable.
    keys = [e.order_id for e in batch.events]
    if conn.execute("SELECT 1 FROM public.orders WHERE order_id = ANY(%s) LIMIT 1", (keys,)).fetchone():
        raise ValueError("Order already belongs to development")
    with conn.cursor().copy("COPY serving.feed FROM STDIN") as copy:
        for e in batch.events:
            copy.write_row((e.order_id, e.accepted_at, e.zone, e.merchant_id, e.prep_minutes, e.traffic))
    conn.execute("UPDATE serving.clock SET complete_before=%s, last_batch=%s",
                 (batch.complete_before, fingerprint))
    return "applied"


if __name__ == "__main__":
    try:
        batch = Batch.model_validate_json(sys.stdin.buffer.read())
        with psycopg.connect(host="db", dbname="eta", user="postgres", connect_timeout=10) as conn:
            status = apply_batch(conn, batch)
        print(status, len(batch.events), "complete before", batch.complete_before.isoformat())
    except ValidationError as exc:
        issues = [(e["loc"], e["msg"]) for e in exc.errors(include_input=False)[:3]]
        sys.exit(f"Invalid batch: {issues}")
    except ValueError as exc:
        sys.exit(str(exc))
    except psycopg.Error as exc:
        sys.exit(f"Batch transaction failed ({type(exc).__name__}). Check keys and database readiness.")
