"""BUILDER: builds an Order step by step; build() returns the finished, validated order."""
from dataclasses import dataclass, field

from .decorator import apply_extras
from .factory import ServiceFactory
from .singleton import AppConfig
from .strategy import DiscountContext, choose_strategy


class ValidationError(ValueError):
    """Wrong data from the user (shown as a message, not as a crash)."""


@dataclass
class OrderItem:
    garment: str
    qty: int
    service: str
    extras: list
    description: str
    unit_price: int
    line_total: int


@dataclass
class Order:
    items: list = field(default_factory=list)
    subtotal: int = 0
    discount_name: str = "No discount"
    discount_percent: int = 0
    discount_amount: int = 0
    total: int = 0


class OrderBuilder:
    def __init__(self, points=0):
        self._points = points
        self._items = []
        self._promo = ""

    def add_item(self, garment, qty, service, extras=()):
        cfg = AppConfig()
        if garment not in cfg.garments:
            raise ValidationError(f"Unknown garment: {garment}")
        try:
            qty = int(qty)
        except (TypeError, ValueError):
            raise ValidationError("Quantity must be a number")
        if not 1 <= qty <= 50:
            raise ValidationError("Quantity must be from 1 to 50")
        extras = list(extras or [])
        try:
            base = ServiceFactory.create(service, garment, cfg.garments[garment])   # Factory
            decorated = apply_extras(base, extras)                                  # Decorator
        except ValueError as error:
            raise ValidationError(str(error))
        unit = decorated.cost()
        self._items.append(OrderItem(garment, qty, service, extras,
                                     decorated.description(), unit, unit * qty))
        return self                                                                  # chaining

    def with_promo(self, code):
        self._promo = code or ""
        return self

    def build(self):
        if not self._items:
            raise ValidationError("Add at least one item to the order")
        order = Order(items=list(self._items))
        order.subtotal = sum(i.line_total for i in order.items)
        ctx = DiscountContext(sum(i.qty for i in order.items), self._points, self._promo)
        strategy, percent = choose_strategy(ctx)                                     # Strategy
        order.discount_name = strategy.name
        order.discount_percent = percent
        order.discount_amount = round(order.subtotal * percent / 100)
        order.total = order.subtotal - order.discount_amount
        return order
