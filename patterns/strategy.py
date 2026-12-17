"""STRATEGY: discount rules are interchangeable classes; choose_strategy picks the biggest discount."""
from abc import ABC, abstractmethod
from dataclasses import dataclass

from .singleton import AppConfig


@dataclass
class DiscountContext:
    total_items: int          # number of garments in the order
    points: int               # loyalty points of the customer
    promo_code: str = ""      # code typed by the customer


class DiscountStrategy(ABC):
    name = ""

    @abstractmethod
    def percent(self, ctx):
        """Discount percent (0 if the rule does not apply)."""


class NoDiscount(DiscountStrategy):
    name = "No discount"

    def percent(self, ctx):
        return 0


class BulkDiscount(DiscountStrategy):
    name = "Bulk order"

    def percent(self, ctx):
        cfg = AppConfig()
        return cfg.bulk_percent if ctx.total_items >= cfg.bulk_min_items else 0


class LoyaltyDiscount(DiscountStrategy):
    name = "Loyalty"

    def percent(self, ctx):
        for min_points, percent in AppConfig().loyalty_tiers:   # biggest tier first
            if ctx.points >= min_points:
                return percent
        return 0


class PromoDiscount(DiscountStrategy):
    name = "Promo code"

    def percent(self, ctx):
        return AppConfig().promo_codes.get((ctx.promo_code or "").strip().upper(), 0)


STRATEGIES = [NoDiscount(), BulkDiscount(), LoyaltyDiscount(), PromoDiscount()]


def choose_strategy(ctx):
    """Return (strategy, percent) with the biggest discount for this order."""
    best, best_percent = STRATEGIES[0], 0
    for strategy in STRATEGIES:
        percent = strategy.percent(ctx)
        if percent > best_percent:
            best, best_percent = strategy, percent
    return best, best_percent
