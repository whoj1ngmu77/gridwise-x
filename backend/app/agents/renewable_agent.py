"""Renewable Energy Agent: reports solar available this step (persistence forecast)."""

from collections.abc import Callable

from app.agents.messages import SolarReport


class RenewableAgent:
    def __init__(self, solar_profile_kw: Callable[[int], float]):
        """solar_profile_kw(k) -> available solar at step k (a scenario input)."""
        self.profile = solar_profile_kw

    def report(self, k: int) -> SolarReport:
        return SolarReport(available_kw=self.profile(k))
