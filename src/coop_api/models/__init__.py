"""Data models for Coop API responses."""

from .extended import (
    ArticleSustainability,
    Associations,
    AutocompleteResult,
    BonusTransactions,
    CampaignPage,
    ConnectedCard,
    Consumption,
    CurrentUser,
    CustomerData,
    ExpiringPoints,
    FavoriteProduct,
    GroupedRecommendations,
    HealthSummary,
    Household,
    IngredientSuggestion,
    LoyaltySummaryPrevious,
    LoyaltyTransaction,
    MonthlyEarnings,
    PointsMatrix,
    RecipeComment,
    RecipeRating,
    RecommendationResult,
    SearchEntity,
    SearchResultsPage,
    SmartShoppingListData,
    StoreSubPage,
    SuggestedList,
    TimelineSummary,
    UserProfile,
    VoucherDetails,
)
from .global_search import (
    GlobalSearchRequestBody,
    GlobalSearchResponse,
    GlobalSearchResultItem,
    GlobalSearchResults,
)
from .loyalty import (
    BonusLevel,
    LoyaltyBalance,
    LoyaltySummary,
    LoyaltyTimeline,
    PointGrouping,
)
from .offers import (
    Deal,
    PersonalOffer,
    SortingGroup,
    StoreOffer,
)
from .purchase_history import PurchaseHistory, PurchaseHistoryEntry
from .recipe import (
    CookingInstruction,
    RecipeDetail,
    RecipeIngredient,
    RecipeItem,
    RecipePart,
    RecipeSearchResult,
)
from .shopping_list import (
    ShoppingList,
    ShoppingListAction,
    ShoppingListActionType,
    ShoppingListItem,
)
from .store import (
    FavoriteStore,
    Store,
    StoreInfo,
)

__all__ = [
    # Global Search
    "GlobalSearchRequestBody",
    "GlobalSearchResponse",
    "GlobalSearchResultItem",
    "GlobalSearchResults",
    # Loyalty
    "LoyaltyBalance",
    "LoyaltySummary",
    "LoyaltyTimeline",
    "BonusLevel",
    "PointGrouping",
    # Shopping Lists
    "ShoppingList",
    "ShoppingListItem",
    "ShoppingListAction",
    "ShoppingListActionType",
    # Offers
    "PersonalOffer",
    "StoreOffer",
    "SortingGroup",
    "Deal",
    # Store
    "Store",
    "FavoriteStore",
    "StoreInfo",
    # Recipe
    "RecipeSearchResult",
    "RecipeItem",
    "RecipeDetail",
    "RecipePart",
    "RecipeIngredient",
    "CookingInstruction",
    # Purchase History
    "PurchaseHistoryEntry",
    "PurchaseHistory",
    # Extended
    "Household",
    "Associations",
    "PointsMatrix",
    "ExpiringPoints",
    "LoyaltyTransaction",
    "BonusTransactions",
    "MonthlyEarnings",
    "LoyaltySummaryPrevious",
    "TimelineSummary",
    "Consumption",
    "HealthSummary",
    "ConnectedCard",
    "VoucherDetails",
    "UserProfile",
    "FavoriteProduct",
    "CurrentUser",
    "CustomerData",
    "StoreSubPage",
    "CampaignPage",
    "SearchEntity",
    "SearchResultsPage",
    "AutocompleteResult",
    "RecommendationResult",
    "ArticleSustainability",
    "RecipeRating",
    "RecipeComment",
    "SmartShoppingListData",
    "SuggestedList",
    "IngredientSuggestion",
    "GroupedRecommendations",
]
