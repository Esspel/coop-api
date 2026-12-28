"""Global Search models for Coop API."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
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
    def from_dict(cls, data: dict[str, Any]) -> GlobalSearchResultItem:
        return cls(
            id=str(data.get("id") or ""),
            type=str(data.get("type") or ""),
            title=str(data.get("title") or ""),
            description=str(data.get("description") or ""),
            image_url=str(data.get("imageUrl") or data.get("image_url") or ""),
            link_url=str(data.get("linkUrl") or data.get("link_url") or ""),
            raw=data,
        )


@dataclass
class GlobalSearchResults:
    """Container for a section of search results."""
    items: list[GlobalSearchResultItem] = field(default_factory=list)
    total_count: int = 0
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> GlobalSearchResults:
        items = [GlobalSearchResultItem.from_dict(i) for i in data.get("items", []) if isinstance(i, dict)]
        return cls(
            items=items,
            total_count=data.get("totalCount", 0),
            raw=data,
        )


@dataclass
class GlobalSearchResponse:
    """Response from the global search API."""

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
    def from_dict(cls, data: dict[str, Any]) -> GlobalSearchResponse:
        return cls(
            results=GlobalSearchResults.from_dict(data.get("results", {})),
            related_results=GlobalSearchResults.from_dict(data.get("relatedResults", {})),
            related_queries=list(data.get("relatedQueries", [])),
            stores_results=GlobalSearchResults.from_dict(data.get("storesResults", {})),
            pointshop_results=GlobalSearchResults.from_dict(data.get("pointshopResults", {})),
            editorial_content_results=GlobalSearchResults.from_dict(data.get("editorialContentResults", {})),
            recipes_results=GlobalSearchResults.from_dict(data.get("recipesResults", {})),
            recipe_categories_results=GlobalSearchResults.from_dict(data.get("recipeCategoriesResults", {})),
            raw=data,
        )


@dataclass
class GlobalSearchRequestBody:
    """Request body for the global search API."""

    session: dict[str, Any] = field(default_factory=dict)
    user: dict[str, Any] = field(default_factory=lambda: {
        "dyid": None,
        "active_consent_accepted": True,
        "dyid_server": None,
    })
    query: str = ""
    custom_data: dict[str, Any] = field(default_factory=lambda: {"consent": False})
    results_options: dict[str, Any] = field(default_factory=dict)
    stores_results_options: dict[str, Any] = field(default_factory=dict)
    editorial_content_results_options: dict[str, Any] = field(default_factory=dict)
    pointshop_results_options: dict[str, Any] = field(default_factory=dict)
    recipes_results_options: dict[str, Any] = field(default_factory=dict)
    recipes_is_food_box: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "session": self.session,
            "user": self.user,
            "query": self.query,
            "customData": self.custom_data,
            "resultsOptions": self.results_options,
            "storesResultsOptions": self.stores_results_options,
            "editorialContentResultsOptions": self.editorial_content_results_options,
            "pointshopResultsOptions": self.pointshop_results_options,
            "recipesResultsOptions": self.recipes_results_options,
        }

    @classmethod
    def build(
        cls,
        query: str = "",
        *,
        results_take: int = 4,
        stores_take: int = 4,
        editorial_take: int = 4,
        pointshop_take: int = 6,
        recipes_take: int = 5,
        recipes_is_food_box: bool = False,
    ) -> GlobalSearchRequestBody:
        """Build a request body with configurable options."""
        now = datetime.now(timezone.utc)
        ts = now.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3] + "Z"

        # Live-verified 2026-12-28: upstream honours skip/take and ignores
        # pagination{from,size} (results_take had no effect). Send both so
        # either interpretation caps the section size.
        def _opts(size: int) -> dict[str, Any]:
            return {"skip": 0, "take": size, "pagination": {"from": 0, "size": size}}

        return cls(
            query=query,
            recipes_is_food_box=recipes_is_food_box,
            results_options=_opts(results_take),
            stores_results_options=_opts(stores_take),
            editorial_content_results_options=_opts(editorial_take),
            pointshop_results_options={
                "filters": [
                    {"attributeName": "validityStartDate", "values": [{"from": ts, "includeLower": True, "includeUpper": False}]},
                    {"attributeName": "validityEndDate", "values": [{"from": ts, "includeLower": True, "includeUpper": False}]},
                ],
                **_opts(pointshop_take),
            },
            recipes_results_options={
                "isFoodBox": recipes_is_food_box,
                **_opts(recipes_take),
            },
        )
