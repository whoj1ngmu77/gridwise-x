"""Typed messages the agents exchange each step (spec v0.2, section 6).

Frozen Pydantic models: a message cannot be changed after it is sent, and
every field is validated when it is created.
"""

from pydantic import BaseModel, ConfigDict, Field


class Message(BaseModel):
    model_config = ConfigDict(frozen=True)


class EVStatus(Message):
    ev_id: str
    soc_pct: float
    energy_required_kwh: float = Field(ge=0)
    max_power_kw: float = Field(gt=0)
    efficiency: float
    laxity_min: float  # vs the conservative deadline; negative = cannot finish in time


class DepartureEstimate(Message):
    ev_id: str
    lower_h: float
    point_h: float
    upper_h: float
    coverage_target: float
    n_calib: int
    fallback_used: bool  # True = no calibrated model, wide default interval


class SolarReport(Message):
    available_kw: float = Field(ge=0)
    method: str = "persistence"


class ViolationReport(Message):
    constraint: str
    subject: str
    message: str


class ValidationResult(Message):
    approved: bool
    violations: list[ViolationReport] = []


class LogEntry(Message):
    """One line of the agent log the UI will show; text is built from real values."""

    k: int
    agent: str
    level: str  # "info" | "warning" | "critical"
    text: str
