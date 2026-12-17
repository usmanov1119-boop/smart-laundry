"""DECORATOR: extras wrap a service and add to its cost(); extras can be stacked."""
from .factory import Service


class ServiceDecorator(Service):
    def __init__(self, inner):
        self.inner = inner
        self.garment = inner.garment
        self.base_price = inner.base_price

    def cost(self):
        return self.inner.cost()

    def description(self):
        return self.inner.description()


class StainRemovalDecorator(ServiceDecorator):
    def cost(self):
        return self.inner.cost() + 200

    def description(self):
        return self.inner.description() + " + stain removal"


class FragranceDecorator(ServiceDecorator):
    def cost(self):
        return self.inner.cost() + 100

    def description(self):
        return self.inner.description() + " + fragrance"


class ExpressDecorator(ServiceDecorator):
    """Express (same day) costs +30% of everything wrapped so far."""

    def cost(self):
        return round(self.inner.cost() * 1.3)

    def description(self):
        return self.inner.description() + " + express"


# order matters for percent-based extras, so express is always applied LAST
EXTRAS = {
    "stain": StainRemovalDecorator,
    "fragrance": FragranceDecorator,
    "express": ExpressDecorator,
}
EXTRAS_ORDER = ["stain", "fragrance", "express"]


def apply_extras(service, extras):
    for name in extras:
        if name not in EXTRAS:
            raise ValueError(f"Unknown extra option: {name}")
    for name in EXTRAS_ORDER:
        if name in extras:
            service = EXTRAS[name](service)
    return service
