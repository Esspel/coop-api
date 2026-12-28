"""Configuration and constants for Coop API."""

from dataclasses import dataclass
from typing import Final

# --- Base URLs ---
API_BASE: Final[str] = "https://external.api.coop.se/loyalty"
TOKEN_URL: Final[str] = "https://www.coop.se/api/spa/token"

# Subscription keys for different API domains
DEFAULT_SUB_KEY: Final[str] = "3becf0ce306f41a1ae94077c16798187"
RECEIPT_SUB_KEY: Final[str] = "1859ada0cc7f4a60b6b9a60a60adc75d"
STORE_SUB_KEY: Final[str] = "990520e65cc44eef89e9e9045b57f4e9"
SMART_SHOPPING_LIST_SUB_KEY: Final[str] = "4dd47c7949da4e76999607ffb9b5659e"

# Shopping Lists API
SHOPPING_LIST_BASE: Final[str] = "https://proxy.api.coop.se/digital/shoppinglist"

# Personal Offers API
PERSONAL_OFFERS_BASE: Final[str] = "https://external.api.coop.se/digital/personaloffers"

# Store API
STORE_BASE: Final[str] = "https://proxy.api.coop.se/external/store"
OFFERS_BASE: Final[str] = "https://external.api.coop.se/dke/offers"

# Recipe Search API
RECIPE_SEARCH_URL: Final[str] = "https://external.api.coop.se/personalization/search/recipes"
RECIPE_DETAIL_BASE: Final[str] = "https://proxy.api.coop.se/external/recipe"

# Global Search API
GLOBAL_SEARCH_URL: Final[str] = "https://external.api.coop.se/personalization/search/global"
GLOBAL_SEARCH_SUB_KEY: Final[str] = "3becf0ce306f41a1ae94077c16798187"

# User Profile API
PROFILE_BASE: Final[str] = "https://external.api.coop.se/digital/profileapi"

# Customer data API (own record: addresses, engagements/membership)
CUSTOMER_BASE: Final[str] = "https://external.api.coop.se/digital/customers"

# Smart Shopping List API (external host, v3)
SMART_SHOPPING_LIST_BASE: Final[str] = "https://external.api.coop.se/digital/shoppinglist"

# Personalization search (products, stores, autocomplete, pointshop, recommend)
PERSONALIZATION_BASE: Final[str] = "https://external.api.coop.se/personalization"

# Article sustainability service
ARTICLE_BASE: Final[str] = "https://external.api.coop.se/articleservice"

# API Versions
API_V1: Final[str] = "v1"
API_V2: Final[str] = "v2"
API_V3: Final[str] = "v3"
API_V4: Final[str] = "v4"
API_V5: Final[str] = "v5"
API_V6: Final[str] = "v6"
API_V7: Final[str] = "v7"

# HTTP Defaults
DEFAULT_TIMEOUT: Final[float] = 15.0
HTTP_TIMEOUT: Final[float] = DEFAULT_TIMEOUT
MAX_RETRIES: Final[int] = 2
RETRY_BACKOFF_SECONDS: Final[float] = 1.0

# Query Limits
MAX_QUERY_LENGTH: Final[int] = 200
MAX_LIMIT: Final[int] = 50
MIN_LIMIT: Final[int] = 1

# Valid placement and unit values from Coop API
VALID_PLACEMENTS: Final[list[str]] = [
    "Alkohol",
    "Bakning · Efterrätter · Frukost",
    "Barn · Baby",
    "Bröd",
    "Djupfryst",
    "Drycker",
    "Erbjudanden",
    "Frukt och grönt",
    "Godis · Snacks",
    "Huvudingrediens",
    "Hygien",
    "Konserver · Skafferi",
    "Kryddor · Smaksättare",
    "Mejeri",
    "Mos · Pasta · Ris",
    "Städa · Tvätta · Diska",
    "Övrigt",
]

VALID_UNITS: Final[list[str]] = [
    "dl",
    "g",
    "kg",
    "l",
    "pkt",
    "st",
]


@dataclass(frozen=True)
class CoopAPIConfig:
    """Runtime configuration for Coop API client."""

    session_cookie: str
    subscription_key: str | None = None

    @property
    def effective_sub_key(self) -> str:
        """Return the subscription key to use, falling back to default."""
        if self.subscription_key and self.subscription_key.strip():
            return self.subscription_key.strip()
        return DEFAULT_SUB_KEY
