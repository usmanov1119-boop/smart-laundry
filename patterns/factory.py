"""FACTORY METHOD: ServiceFactory.create(...) returns the right service object."""
from abc import ABC, abstractmethod


class Service(ABC):
    """Common interface of all laundry services (also the base of the Decorator pattern)."""

    label = ""

    def __init__(self, garment, base_price):
        self.garment = garment
        self.base_price = base_price

    @abstractmethod
    def cost(self):
        """Price of ONE garment for this service."""

    def description(self):
        return f"{self.label} {self.garment}"


class WashService(Service):
    label = "Wash"
    factor = 1.0

    def cost(self):
        return round(self.base_price * self.factor)


class DryCleanService(Service):
    label = "Dry clean"
    factor = 2.0

    def cost(self):
        return round(self.base_price * self.factor)


class IronService(Service):
    label = "Iron"
    factor = 0.6

    def cost(self):
        return round(self.base_price * self.factor)


class ServiceFactory:
    """Creates the right Service object from a short name."""

    _registry = {
        "wash": WashService,
        "dry_clean": DryCleanService,
        "iron": IronService,
    }

    @classmethod
    def kinds(cls):
        return list(cls._registry)

    @classmethod
    def create(cls, kind, garment, base_price):
        try:
            service_class = cls._registry[kind]
        except KeyError:
            raise ValueError(f"Unknown service: {kind}")
        return service_class(garment, base_price)
