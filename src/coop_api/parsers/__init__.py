"""Parsers and utility functions for Coop API."""

from .utils import (
    parse_store_deals,
    detect_placement,
    normalize_url,
)

__all__ = [
    "parse_store_deals",
    "detect_placement",
    "normalize_url",
]