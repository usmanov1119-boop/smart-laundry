"""Catalogue content for the pages (names, categories, lead times).

Prices are NOT stored here: they come from AppConfig + ServiceFactory, so the catalogue
always shows the same numbers that the order builder will charge.
"""
from patterns.factory import ServiceFactory
from patterns.singleton import AppConfig

CATEGORIES = [
    {"id": "everyday", "name": "Everyday clothes", "text": "Shirts, trousers, T-shirts and jeans.", "icon": "shirt"},
    {"id": "outerwear", "name": "Outerwear", "text": "Coats, jackets, down jackets and raincoats.", "icon": "coat"},
    {"id": "shoes", "name": "Shoes", "text": "Sneakers, boots and shoes.", "icon": "shoes"},
    {"id": "suits", "name": "Suits", "text": "Business suits and waistcoats.", "icon": "suit"},
    {"id": "dresses", "name": "Dresses", "text": "Everyday and evening dresses.", "icon": "dress"},
    {"id": "home", "name": "Home textiles", "text": "Bedding, blankets, curtains.", "icon": "bedding"},
    {"id": "leather", "name": "Leather and suede", "text": "Jackets, bags and accessories.", "icon": "leather"},
    {"id": "delicate", "name": "Delicate fabrics", "text": "Silk, wool, cashmere.", "icon": "silk"},
]

# garment key -> (category, name, short text, days, services that make sense)
GARMENTS = {
    "shirt":    ("everyday", "Shirt", "Gentle wash and careful ironing of collar and cuffs.", 2, ["wash", "dry_clean", "iron"]),
    "trousers": ("everyday", "Trousers", "Creases, coffee stains and signs of wear.", 2, ["wash", "dry_clean", "iron"]),
    "coat":     ("outerwear", "Coat", "Cleaning of wool and heavy coats without losing shape.", 4, ["dry_clean", "iron"]),
    "jacket":   ("outerwear", "Jacket", "Down jackets, parkas and windbreakers.", 3, ["wash", "dry_clean"]),
    "shoes":    ("shoes", "Pair of shoes", "Deep cleaning and refreshing of the material.", 3, ["wash", "dry_clean"]),
    "suit":     ("suits", "Suit (2-piece)", "Jacket and trousers, steaming and finishing.", 3, ["dry_clean", "iron"]),
    "dress":    ("dresses", "Dress", "Evening and everyday dresses, including decorated ones.", 3, ["wash", "dry_clean", "iron"]),
    "bedding":  ("home", "Bedding set", "Duvet cover, sheet and pillowcases.", 2, ["wash", "iron"]),
    "leather":  ("leather", "Leather item", "Soft cleaning, conditioning and protection for leather or suede.", 5, ["dry_clean"]),
    "silk":     ("delicate", "Silk item", "Hand treatment of delicate fabrics.", 4, ["wash", "dry_clean"]),
}


def build_catalog():
    """Everything the front-end needs: categories, items with a price per service."""
    cfg = AppConfig()
    items = []
    for key, (category, name, text, days, services) in GARMENTS.items():
        prices = {s: ServiceFactory.create(s, key, cfg.garments[key]).cost() for s in services}
        items.append({"key": key, "category": category, "name": name, "text": text,
                      "days": days, "services": services, "prices": prices,
                      "from": min(prices.values())})
    for category in CATEGORIES:
        mine = [i for i in items if i["category"] == category["id"]]
        category["from"] = min(i["from"] for i in mine)
        category["count"] = len(mine)
    return {"categories": CATEGORIES, "items": items}
