"""
Coop API - Shared library for Coop Sverige API integration.

This library provides both async (for Home Assistant) and sync (for MCP)
clients for interacting with Coop's APIs.
"""

from .client_async import CoopAsyncClient
from .client_sync import CoopSyncClient
from .config import CoopAPIConfig
from .exceptions import (
    CoopAPIError,
    CoopAuthError,
    CoopConnectionError,
    CoopNotFoundError,
    CoopRateLimitError,
    CoopValidationError,
)
from .models import (
    BonusLevel,
    CookingInstruction,
    Deal,
    FavoriteStore,
    LoyaltyBalance,
    LoyaltySummary,
    LoyaltyTimeline,
    PersonalOffer,
    PointGrouping,
    PurchaseHistory,
    PurchaseHistoryEntry,
    RecipeDetail,
    RecipeIngredient,
    RecipeItem,
    RecipePart,
    RecipeSearchResult,
    ShoppingList,
    ShoppingListAction,
    ShoppingListActionType,
    ShoppingListItem,
    SortingGroup,
    Store,
    StoreInfo,
    StoreOffer,
)
from .parsers import (
    detect_placement,
    normalize_url,
    parse_quantity_and_unit,
    parse_store_deals,
)

__version__ = "0.1.2"

__all__ = [
    # Config
    "CoopAPIConfig",
    # Exceptions
    "CoopAPIError",
    "CoopAuthError",
    "CoopConnectionError",
    "CoopRateLimitError",
    "CoopValidationError",
    "CoopNotFoundError",
    # Models
    "LoyaltyBalance",
    "LoyaltySummary",
    "LoyaltyTimeline",
    "BonusLevel",
    "PointGrouping",
    "ShoppingList",
    "ShoppingListItem",
    "ShoppingListAction",
    "ShoppingListActionType",
    "PersonalOffer",
    "StoreOffer",
    "SortingGroup",
    "Deal",
    "Store",
    "FavoriteStore",
    "StoreInfo",
    "RecipeSearchResult",
    "RecipeItem",
    "RecipeDetail",
    "RecipePart",
    "RecipeIngredient",
    "CookingInstruction",
    "PurchaseHistoryEntry",
    "PurchaseHistory",
    # Clients
    "CoopAsyncClient",
    "CoopSyncClient",
    # Parsers
    "parse_store_deals",
    "detect_placement",
    "normalize_url",
    "parse_quantity_and_unit",
]
