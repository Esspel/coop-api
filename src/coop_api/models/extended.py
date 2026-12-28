"""Models for extended Coop endpoints: profile, household, search, recipes, smart lists."""

from dataclasses import dataclass, field
from typing import Any


def _d(v: Any) -> dict[str, Any]:
    return v if isinstance(v, dict) else {}


@dataclass
class Household:
    id: str = ""
    members: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Household":
        return cls(id=str(data.get("id") or ""), members=[m for m in data.get("members") or [] if isinstance(m, dict)], raw=data)

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)

    model_dump = to_dict


@dataclass
class Associations:
    associations: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Associations":
        # Live shape: {"associations": ["Coop Östra ekonomisk förening", ...]}
        # — plain strings, not objects. Dict entries are kept as-is.
        out: list[dict[str, Any]] = []
        for a in data.get("associations") or []:
            if isinstance(a, dict):
                out.append(a)
            elif isinstance(a, str) and a:
                out.append({"name": a})
        return cls(associations=out, raw=data)

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)

    model_dump = to_dict


@dataclass
class PointsMatrix:
    levels: list[Any] = field(default_factory=list)
    personal_level: Any = None
    description: str = ""
    matrix_id: Any = None
    currency: str = ""
    selection_criteria: Any = None
    valid_from: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PointsMatrix":
        return cls(
            levels=data.get("levels") or [],
            personal_level=data.get("personalLevel"),
            description=str(data.get("description") or ""),
            matrix_id=data.get("matrixId"),
            currency=str(data.get("currency") or ""),
            selection_criteria=data.get("selectionCriteria"),
            valid_from=str(data.get("validFrom") or ""),
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)

    model_dump = to_dict


@dataclass
class ExpiringPoints:
    amount: Any = None
    expiry_date: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ExpiringPoints":
        return cls(amount=data.get("amount"), expiry_date=str(data.get("expiryDate") or ""), raw=data)

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)

    model_dump = to_dict


@dataclass
class LoyaltyTransaction:
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LoyaltyTransaction":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class BonusTransactions:
    categories: list[Any] = field(default_factory=list)
    transactions: list[LoyaltyTransaction] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BonusTransactions":
        return cls(
            categories=data.get("categories") or [],
            transactions=[LoyaltyTransaction.from_dict(t) for t in data.get("transactions") or [] if isinstance(t, dict)],
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)

    model_dump = to_dict


@dataclass
class MonthlyEarnings:
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MonthlyEarnings":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class LoyaltySummaryPrevious:
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LoyaltySummaryPrevious":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class TimelineSummary:
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TimelineSummary":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class Consumption:
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Consumption":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class HealthSummary:
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "HealthSummary":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class ConnectedCard:
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ConnectedCard":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class VoucherDetails:
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VoucherDetails":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class UserProfile:
    profile_id: str = ""
    user_id: str = ""
    price_type: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "UserProfile":
        return cls(
            profile_id=str(data.get("profileId") or ""),
            user_id=str(data.get("userId") or ""),
            price_type=str(data.get("priceType") or ""),
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)

    model_dump = to_dict


@dataclass
class FavoriteProduct:
    product_id: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | str | int) -> "FavoriteProduct":
        if isinstance(data, (str, int)):
            return cls(product_id=str(data), raw={"productId": data})
        return cls(product_id=str(data.get("productId") or data.get("id") or ""), raw=data)

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)

    model_dump = to_dict


@dataclass
class CurrentUser:
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CurrentUser":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class CustomerData:
    """Own customer record from /digital/customers/customer/data/me.

    Shape (live-verified 2026-12-28): {id, status, created, addresses[],
    engagements[] (LOGIN / MEMBERSHIP with associationName + validFrom /
    HOUSEHOLD), information{...}, identifications[]}. Serialized output
    redacts information.socialSecurityNumber — consumers (MCP/HA) must
    never receive or persist the personal identity number.
    """

    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CustomerData":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        import copy

        data = copy.deepcopy(self.raw)
        info = data.get("information") if isinstance(data, dict) else None
        if isinstance(info, dict):
            info.pop("socialSecurityNumber", None)
        return data

    model_dump = to_dict


@dataclass
class StoreSubPage:
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StoreSubPage":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class CampaignPage:
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CampaignPage":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class SearchEntity:
    id: str = ""
    type: str = ""
    title: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SearchEntity":
        return cls(
            id=str(data.get("id") or data.get("ID") or ""),
            type=str(data.get("type") or ""),
            title=str(data.get("title") or data.get("name") or data.get("Name") or ""),
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)

    model_dump = to_dict


@dataclass
class SearchResultsPage:
    items: list[SearchEntity] = field(default_factory=list)
    count: int = 0
    facets: list[Any] = field(default_factory=list)
    query_used: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SearchResultsPage":
        r = _d(data.get("results")) or data
        return cls(
            items=[SearchEntity.from_dict(i) for i in r.get("items") or [] if isinstance(i, dict)],
            count=int(r.get("count") or 0),
            facets=r.get("facets") or [],
            query_used=str(data.get("queryUsed") or r.get("queryUsed") or ""),
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)

    model_dump = to_dict


@dataclass
class AutocompleteResult:
    queries: Any = field(default_factory=list)
    custom_data: dict[str, Any] = field(default_factory=dict)
    # Live upstream sends an object {query, scopes, scopeAttributeName};
    # keep it structured (str() mangled it into a Python-repr string).
    scoped_query: Any = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AutocompleteResult":
        return cls(
            queries=data.get("queries") or [],
            custom_data=_d(data.get("customData")),
            scoped_query=data.get("scopedQuery") or "",
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)

    model_dump = to_dict


@dataclass
class RecommendationResult:
    items: list[SearchEntity] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecommendationResult":
        r = _d(data.get("results")) or data
        return cls(items=[SearchEntity.from_dict(i) for i in r.get("items") or [] if isinstance(i, dict)], raw=data)

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)

    model_dump = to_dict


@dataclass
class ArticleSustainability:
    article_id: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any], article_id: str = "") -> "ArticleSustainability":
        return cls(article_id=article_id or str(data.get("id") or ""), raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class RecipeRating:
    rating: Any = None
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecipeRating":
        return cls(rating=data.get("rating") if isinstance(data, dict) else data, raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw) if isinstance(self.raw, dict) else {"rating": self.rating}

    model_dump = to_dict


@dataclass
class RecipeComment:
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecipeComment":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class SmartShoppingListData:
    household_members: list[Any] = field(default_factory=list)
    shopping_lists: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SmartShoppingListData":
        return cls(
            household_members=data.get("householdMembers") or [],
            shopping_lists=[x for x in data.get("shoppingLists") or [] if isinstance(x, dict)],
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)

    model_dump = to_dict


@dataclass
class SuggestedList:
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SuggestedList":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class IngredientSuggestion:
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "IngredientSuggestion":
        return cls(raw=data)

    def to_dict(self) -> dict[str, Any]:
        return dict(self.raw)

    model_dump = to_dict


@dataclass
class GroupedRecommendations:
    groups: list[Any] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GroupedRecommendations":
        return cls(groups=data.get("groups") or [], raw=data)

    def to_dict(self) -> dict[str, Any]:
        from dataclasses import asdict

        return asdict(self)

    model_dump = to_dict
