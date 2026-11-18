"""This process counts its own model spend. Catalog load is not included."""

from datetime import date, datetime


class SpendLedger:
    def __init__(self, monthly_cap: float, daily_cap: float) -> None:
        self.monthly_cap = monthly_cap
        self.daily_cap = daily_cap
        self._today = date.min
        self._daily = 0.0
        self._month = (0, 0)
        self._monthly = 0.0

    def seed_usd(self, monthly: float, daily: float, when: date | None = None) -> None:
        today = when or datetime.now().date()
        self._today = today
        self._daily = daily
        self._month = (today.year, today.month)
        self._monthly = monthly

    def paused(self, when: date | None = None) -> bool:
        self._roll(when or datetime.now().date())
        return self._daily >= self.daily_cap or self._monthly >= self.monthly_cap

    def add(self, usd: float, when: date | None = None) -> None:
        self._roll(when or datetime.now().date())
        self._daily += usd
        self._monthly += usd

    def _roll(self, today: date) -> None:
        if today != self._today:
            self._today = today
            self._daily = 0.0
        month = (today.year, today.month)
        if month != self._month:
            self._month = month
            self._monthly = 0.0
