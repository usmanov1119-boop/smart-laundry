"""Creates demo data for the presentation:  python seed_demo.py

Accounts:   admin / admin123 (staff)      demo / demo123 (customer with 3 orders)
"""
from werkzeug.security import generate_password_hash

import repository
from app import create_app
from patterns.facade import LaundryFacade

create_app()                                   # creates the database and the admin account
if repository.get_user_by_username("demo") is None:
    user_id = repository.create_user("demo", generate_password_hash("demo123"))
    facade = LaundryFacade()

    first = facade.place_order(user_id, [
        {"garment": "shirt", "qty": 3, "service": "wash", "extras": ["fragrance"]},
        {"garment": "trousers", "qty": 2, "service": "iron"}])
    for _ in range(4):                         # delivered order -> earns loyalty points
        facade.advance_order(first)

    second = facade.place_order(user_id, [
        {"garment": "coat", "qty": 1, "service": "dry_clean", "extras": ["stain"]}])
    facade.advance_order(second)               # washing

    facade.place_order(user_id, [
        {"garment": "bedding", "qty": 2, "service": "wash", "extras": ["express"]}], promo="WELCOME10")
    print("Demo data created: demo / demo123")
else:
    print("Demo data already exists")
