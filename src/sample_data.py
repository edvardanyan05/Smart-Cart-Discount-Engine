"""Sample catalogue, carts and store promotions.

The console demo (``main.py``) and the desktop interface (``gui.py``) both
use this data, so it is defined once here instead of in either front end.
"""

from __future__ import annotations

from .discounts import IDiscountRule
from .factory import DiscountFactory
from .models import Cart, Product

CATALOG: dict[str, Product] = {
    p.id: p
    for p in (
        Product("P001", "Laptop Pro 14", 1200.00, "Electronics"),
        Product("P002", "Wireless Headphones", 150.00, "Electronics"),
        Product("P003", "Cotton T-Shirt", 25.00, "Clothing"),
        Product("P004", "Denim Jeans", 60.00, "Clothing"),
        Product("P005", "Coffee Beans 1kg", 18.50, "Grocery"),
        Product("P006", "Paperback Novel", 14.99, "Books"),
    )
}
"""Every product the store sells, keyed by product id."""

SAMPLE_CART_LINES: dict[str, int] = {
    "P001": 1,
    "P002": 2,
    "P003": 3,
    "P004": 1,
    "P005": 4,
    "P006": 2,
}
"""``{product_id: quantity}`` for the sample cart (subtotal $1,738.98)."""


def build_cart(lines: dict[str, int]) -> Cart:
    """Build a cart from ``{product_id: quantity}`` using ``CATALOG``."""
    cart = Cart()
    for product_id, quantity in lines.items():
        cart.add_item(CATALOG[product_id], quantity)
    return cart


def build_standard_rules() -> list[IDiscountRule]:
    """Create the store's rules through the factory.

    Stackable: Clothing Sale (20% clothing) and Loyalty Bundle (2% + $10 off
    $100). Exclusive: Electronics Week (10% electronics), Big Spender ($100
    off $1,000) and Site-wide Sale (5% of everything).
    """
    clothing_sale = DiscountFactory.create(
        "percentage", name="Clothing Sale", percentage=20, category="Clothing"
    )
    # A composite rule defined as data, the way it might come from a config file.
    loyalty_bundle = DiscountFactory.create_from_config(
        {
            "type": "composite",
            "name": "Loyalty Bundle",
            "mode": "sum",
            "rules": [
                {"type": "percentage", "name": "Member 2%", "percentage": 2},
                {"type": "threshold", "name": "Member $10", "threshold": 100, "amount": 10},
            ],
        }
    )
    electronics_week = DiscountFactory.create(
        "percentage",
        name="Electronics Week",
        percentage=10,
        category="electronics",  # category matching is case-insensitive
        is_stackable=False,
    )
    big_spender = DiscountFactory.create(
        "threshold", name="Big Spender", threshold=1000, amount=100, is_stackable=False
    )
    site_wide = DiscountFactory.create(
        "percentage", name="Site-wide Sale", percentage=5, is_stackable=False
    )
    return [clothing_sale, loyalty_bundle, electronics_week, big_spender, site_wide]
