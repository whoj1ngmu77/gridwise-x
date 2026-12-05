"""Battery and charging model (spec v0.2, section A4).

Conventions
-----------
* Power is facility-side (charger input) unless a name says otherwise.
* Energy in kWh, time in hours, SoC in percent; units are part of every name.
* Efficiency is applied in exactly one place: EVState.apply_charging.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

ENERGY_TOL_KWH = 1e-9  # floating-point tolerance for energy comparisons
POWER_TOL_KW = 1e-9  # floating-point tolerance for power limits


class ChargerType(StrEnum):
    AC = "AC"
    DC = "DC"


# Spec A3 defaults: facility-side rating and lumped charger-to-battery efficiency.
CHARGER_RATING_KW = {ChargerType.AC: 22.0, ChargerType.DC: 50.0}
CHARGER_EFFICIENCY = {ChargerType.AC: 0.90, ChargerType.DC: 0.93}


class ChargingError(ValueError):
    """A requested charging action violates the physical model."""


class EVSpec(BaseModel):
    """Fixed parameters of one EV charging session. Immutable after creation."""

    model_config = ConfigDict(frozen=True)

    ev_id: str = Field(min_length=1)
    capacity_kwh: float = Field(ge=10, le=120)
    initial_soc_pct: float = Field(ge=0, le=100)
    target_soc_pct: float = Field(ge=0, le=100)
    charger_type: ChargerType
    charger_rating_kw: float = Field(gt=0)
    vehicle_max_kw: float | None = Field(default=None, gt=0)
    efficiency: float = Field(ge=0.5, le=1.0)
    arrival_h: float = Field(ge=0)
    declared_departure_h: float

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        if self.target_soc_pct <= self.initial_soc_pct:
            raise ValueError("target_soc_pct must be greater than initial_soc_pct")
        if self.declared_departure_h <= self.arrival_h:
            raise ValueError("declared_departure_h must be after arrival_h")
        return self

    @property
    def max_power_kw(self) -> float:
        """P̄_i = min(charger rating, vehicle acceptance), both facility-side (A3)."""
        if self.vehicle_max_kw is None:
            return self.charger_rating_kw
        return min(self.charger_rating_kw, self.vehicle_max_kw)

    @property
    def target_energy_kwh(self) -> float:
        return self.capacity_kwh * self.target_soc_pct / 100


@dataclass(frozen=True)
class ChargeStep:
    """Energy bookkeeping for one applied time step (all kWh)."""

    drawn_kwh: float  # facility-side, supplied by grid + solar
    stored_kwh: float  # battery-side gain
    loss_kwh: float  # conversion losses


@dataclass
class EVState:
    """Changing state of one EV. Energy is stored; SoC is derived from it."""

    spec: EVSpec
    energy_kwh: float
    total_drawn_kwh: float = 0.0
    total_stored_kwh: float = 0.0
    total_loss_kwh: float = 0.0

    @classmethod
    def from_spec(cls, spec: EVSpec) -> Self:
        return cls(spec=spec, energy_kwh=spec.capacity_kwh * spec.initial_soc_pct / 100)

    @property
    def soc_pct(self) -> float:
        return 100 * self.energy_kwh / self.spec.capacity_kwh

    def energy_required_kwh(self) -> float:
        """Battery-side energy still needed to reach the target (A4)."""
        return max(0.0, self.spec.target_energy_kwh - self.energy_kwh)

    def facility_energy_required_kwh(self) -> float:
        """Facility-side energy grid + solar must supply for the remainder."""
        return self.energy_required_kwh() / self.spec.efficiency

    def is_target_reached(self) -> bool:
        return self.energy_required_kwh() <= ENERGY_TOL_KWH

    def apply_charging(self, power_kw: float, dt_h: float) -> ChargeStep:
        """Apply constant facility-side power for one step (zero-order hold).

        Validates everything first, then updates state, so a rejected call
        leaves the EV unchanged. Never silently trims an invalid request.
        """
        if dt_h <= 0:
            raise ChargingError(f"{self.spec.ev_id}: dt_h must be positive, got {dt_h}")
        if power_kw < -POWER_TOL_KW:
            raise ChargingError(f"{self.spec.ev_id}: negative power {power_kw} kW (no V2G)")
        if power_kw > self.spec.max_power_kw + POWER_TOL_KW:
            raise ChargingError(
                f"{self.spec.ev_id}: {power_kw} kW exceeds limit {self.spec.max_power_kw} kW"
            )
        power_kw = max(power_kw, 0.0)  # treat solver noise like -1e-12 as zero

        drawn_kwh = power_kw * dt_h
        stored_kwh = self.spec.efficiency * drawn_kwh
        if stored_kwh > self.energy_required_kwh() + ENERGY_TOL_KWH:
            raise ChargingError(
                f"{self.spec.ev_id}: would store {stored_kwh:.6f} kWh but only "
                f"{self.energy_required_kwh():.6f} kWh needed (overcharge)"
            )
        loss_kwh = drawn_kwh - stored_kwh

        self.energy_kwh += stored_kwh
        self.total_drawn_kwh += drawn_kwh
        self.total_stored_kwh += stored_kwh
        self.total_loss_kwh += loss_kwh
        return ChargeStep(drawn_kwh=drawn_kwh, stored_kwh=stored_kwh, loss_kwh=loss_kwh)
