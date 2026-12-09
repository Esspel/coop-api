"""Global search models for Coop's personalization/search/global API."""

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class GlobalSearchResultItem:
    """A single item in global search results."""

    id: str = ""
    type: str = ""
    title: str = ""
    description: str = ""
    image_url: str = ""
    link_url: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GlobalSearchResultItem":
        return cls(
            id=str(data.get("id") or ""),
            type=str(data.get("type") or ""),
            title=str(data.get("title") or ""),
            description=str(data.get("description") or ""),
            image_url=str(data.get("imageUrl") or data.get("image_url") or ""),
            link_url=str(data.get("linkUrl") or data.get("link_url") or ""),
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    model_dump = to_dict


@dataclass
class GlobalSearchResults:
    """Container for a section of search results (results, relatedResults, etc.)."""

    items: list[GlobalSearchResultItem] = field(default_factory=list)
    total_count: int = 0
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GlobalSearchResults":
        items = []
        for item in data.get("items") or []:
            if isinstance(item, dict):
                items.append(GlobalSearchResultItem.from_dict(item))
        return cls(
            items=items,
            total_count=int(data.get("count") or data.get("totalCount") or 0),
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    model_dump = to_dict


@dataclass
class GlobalSearchResponse:
    """Full response from the global search API."""

    results: GlobalSearchResults = field(default_factory=GlobalSearchResults)
    related_results: GlobalSearchResults = field(default_factory=GlobalSearchResults)
    related_queries: list[str] = field(default_factory=list)
    stores_results: GlobalSearchResults = field(default_factory=GlobalSearchResults)
    pointshop_results: GlobalSearchResults = field(default_factory=GlobalSearchResults)
    editorial_content_results: GlobalSearchResults = field(default_factory=GlobalSearchResults)
    recipes_results: GlobalSearchResults = field(default_factory=GlobalSearchResults)
    recipe_categories_results: GlobalSearchResults = field(default_factory=GlobalSearchResults)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GlobalSearchResponse":
        return cls(
            results=GlobalSearchResults.from_dict(data.get("results") or {}),
            related_results=GlobalSearchResults.from_dict(data.get("relatedResults") or {}),
            related_queries=list(data.get("relatedQueries") or []),
            stores_results=GlobalSearchResults.from_dict(data.get("storesResults") or {}),
            pointshop_results=GlobalSearchResults.from_dict(data.get("pointshopResults") or {}),
            editorial_content_results=GlobalSearchResults.from_dict(data.get("editorialContentResults") or {}),
            recipes_results=GlobalSearchResults.from_dict(data.get("recipesResults") or {}),
            recipe_categories_results=GlobalSearchResults.from_dict(data.get("recipeCategoriesResults") or {}),
            raw=data,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    model_dump = to_dict


@dataclass
class GlobalSearchRequestBody:
    """Request body for global search API."""

    query: str
    sections: dict[str, dict[str, int]] = field(default_factory=dict)
    filters: dict[str, Any] = field(default_factory=dict)
    custom_data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "sections": self.sections,
            "filters": self.filters,
            "customData": self.custom_data,
        }

    @classmethod
    def create_default(cls, query: str) -> "GlobalSearchRequestBody":
        """Create a default request body with standard sections and filters."""
        now_iso = datetime.now().isoformat() + "Z"
        return cls(
            query=query,
            sections={
                "results": {"skip": 0, "take": 10},
                "relatedResults": {"skip": 0, "take": 5},
                "relatedQueries": {"skip": 0, "take": 5},
                "storesResults": {"skip": 0, "take": 5},
                "pointshopResults": {"skip": 0, "take": 5},
                "editorialContentResults": {"skip": 0, "take": 5},
                "recipesResults": {"skip": 0, "take": 5},
                "recipeCategoriesResults": {"skip": 0, "take": 5},
            },
            filters={
                "pointshop": {
                    "validFrom": now_iso,
                    "validTo": now_iso,
                },
                "recipes": {
                    "foodBox": False,
                },
            },
            custom_data={
                "consent": True,
            },
        )