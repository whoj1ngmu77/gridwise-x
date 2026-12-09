"""Grid Guardian: validates a proposed step against E1-E4. It never edits a schedule."""

from collections.abc import Mapping

from app.agents.messages import ValidationResult, ViolationReport
from app.electrical.battery import EVSpec
from app.electrical.constraints import StepLimits, check_step, dispatch_supply


class GridGuardian:
    def __init__(self, grid_max_kw: float):
        self.grid_max_kw = grid_max_kw

    def validate(
        self, allocation_kw: Mapping[str, float], specs: Mapping[str, EVSpec], solar_kw: float
    ) -> ValidationResult:
        limits = StepLimits(grid_max_kw=self.grid_max_kw, solar_available_kw=solar_kw)
        supply = dispatch_supply(sum(allocation_kw.values()), solar_kw)
        violations = check_step(allocation_kw, specs, supply, limits)
        return ValidationResult(
            approved=not violations,
            violations=[
                ViolationReport(constraint=v.constraint, subject=v.subject, message=v.message)
                for v in violations
            ],
        )
