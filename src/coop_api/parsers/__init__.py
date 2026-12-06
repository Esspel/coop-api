"""Parsers and utility functions for Coop API."""

from .utils import (
    detect_placement,
    normalize_url,
    parse_quantity_and_unit,
    parse_store_deals,
)

__all__ = [
    "parse_store_deals",
    "detect_placement",
    "normalize_url",
    "parse_quantity_and_unit",
]
