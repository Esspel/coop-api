"""
Coop API - Shared library for Coop Sverige API integration.

This library provides both async (for Home Assistant) and sync (for MCP)
clients for interacting with Coop's APIs.
"""

from .config import CoopAPIConfig
from .exceptions import (
    CoopAPIError,
    CoopAuthError,
    CoopConnectionError,
    CoopRateLimitError,
    CoopValidationError,
    CoopNotFoundError,
)
from .models import (
    LoyaltyBalance,
    LoyaltySummary,
    LoyaltyTimeline,
    BonusLevel,
    PointGrouping,
    ShoppingList,
    ShoppingListItem,
    ShoppingListAction,
    ShoppingListActionType,
    PersonalOffer,
    StoreOffer,
    SortingGroup,
    Deal,
    Store,
    FavoriteStore,
    StoreInfo,
    RecipeSearchResult,
    RecipeItem,
    RecipeDetail,
    RecipePart,
    RecipeIngredient,
    CookingInstruction,
    PurchaseHistoryEntry,
    PurchaseHistory,
)
from .client_async import CoopAsyncClient
from .client_sync import CoopSyncClient
from .parsers import (
    parse_store_deals,
    detect_placement,
    normalize_url,
    parse_quantity_and_unit,
)

__version__ = "0.1.1"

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