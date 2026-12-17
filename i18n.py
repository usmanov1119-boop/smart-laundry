"""Display texts for the web layer (labels of statuses, services, extras, money format).

The messages that come from ``patterns/`` are already in English, so they are shown as they are.
"""

STATUS_LABELS = {"new": "Accepted", "washing": "Washing", "drying": "Drying & finishing",
                 "ready": "Ready", "delivered": "Delivered", "cancelled": "Cancelled"}

SERVICE_LABELS = {"wash": "Wash", "dry_clean": "Dry clean", "iron": "Iron"}
EXTRA_LABELS = {"stain": "Stain removal", "fragrance": "Fragrance", "express": "Express"}


def msg(text):
    """Hook for translating a backend message; English is kept as it is."""
    return str(text)


def money(value):
    """12500 -> '12,500'"""
    return f"{int(value):,}"
