"""Synchronous HTTP client for Coop API (for MCP server)."""

import time
from typing import Any

import httpx

from .config import (
    RECIPE_SEARCH_URL,
    RECIPE_DETAIL_BASE,
    DEFAULT_SUB_KEY,
    API_V1,
    MAX_RETRIES,
    RETRY_BACKOFF_SECONDS,
    HTTP_TIMEOUT,
    MAX_QUERY_LENGTH,
)
from .exceptions import CoopAPIError, CoopConnectionError
from .models import (
    RecipeSearchResult,
    RecipeDetail,
)

_LOGGER = None  # Will be set by consumer


class CoopSyncClient:
    """Sync API client for Coop recipe search and detail endpoints."""

    def __init__(self, api_key: str) -> None:
        """Initialize the API client with subscription key."""
        if not api_key:
            raise CoopAPIError("COOP_SUBSCRIPTION_KEY is not set")
        self._api_key = api_key
        self._client = httpx.Client(timeout=HTTP_TIMEOUT)

    @property
    def api_url(self) -> str:
        return f"{RECIPE_SEARCH_URL}?api-version={API_V1}&direct=false"

    def search(
        self,
        query: str | None = None,
        ingredients: list[str] | None = None,
        category: str | None = None,
        limit: int | None = None,
    ) -> RecipeSearchResult:
        """Search recipes, optionally with free text and/or filters.

        Args:
            query: Free text search term (max 200 chars).
            ingredients: List of ingredient names to filter by.
            category: Recipe category name to filter by.
            limit: Maximum number of results to return.

        Returns:
            RecipeSearchResult with results, items, and facets.
        """
        # Build request body
        body: dict[str, Any] = {
            "session": {},
            "user": {
                "dyid": None,
                "active_consent_accepted": True,
                "dyid_server": None,
            },
            "resultsOptions": {"facets": [{"attributeName": "categories", "type": "distinct"}]},
        }

        # Add query if provided (respect max length)
        if query:
            body["query"] = query[:MAX_QUERY_LENGTH] if len(query) > MAX_QUERY_LENGTH else query

        # Build filters list
        filters = []
        if category:
            filters.append({"attributeName": "categories", "values": [category]})

        # Add ingredient filter if provided
        if ingredients:
            filters.append({"attributeName": "ingredients", "values": list(ingredients)})

        if filters:
            body["filters"] = filters

        data = self._post(body)
        return RecipeSearchResult.from_dict(data)

    def categories(self) -> list[str]:
        """Return the distinct category names from the facets."""
        data = self.search()
        return data.categories

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST request with retry logic."""
        url = self.api_url
        last_error: Exception | None = None
        for attempt in range(MAX_RETRIES + 1):
            try:
                response = self._client.post(
                    url,
                    json=payload,
                    headers={
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                        "Ocp-Apim-Subscription-Key": self._api_key,
                    },
                )
                if response.status_code == 401:
                    raise CoopAPIError("Coop API returned 401 Unauthorized")
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as exc:
                raise CoopAPIError(f"Coop API HTTP error {exc.response.status_code}") from exc
            except httpx.HTTPError as exc:
                last_error = exc
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF_SECONDS * (2**attempt))
        raise CoopConnectionError(f"Coop API request failed: {last_error}")

    def get_recipe_by_id(self, recipe_id: int | str) -> RecipeDetail:
        """Get a full recipe by its external ID (the numeric Coop recipe ID).

        Uses Coop's dedicated recipe detail endpoint which returns all
        parts, ingredients, and cooking instructions.

        Args:
            recipe_id: The numeric externalId of the recipe (not the search result id).

        Returns:
            Full recipe detail with recipePart, ingredients, cookingInstructions, etc.
        """
        url = f"{RECIPE_DETAIL_BASE}/recipes/{recipe_id}?api-version={API_V1}"
        response = self._client.get(
            url,
            headers={
                "Accept": "application/json",
                "Ocp-Apim-Subscription-Key": self._api_key,
            },
        )
        response.raise_for_status()
        return RecipeDetail.from_dict(response.json())

    def get_recipes_by_external_ids(self, external_ids: list[int | str]) -> list[RecipeDetail]:
        """Get multiple recipes by their external IDs in one request.

        Args:
            external_ids: List of numeric externalIds of recipes.

        Returns:
            List of full recipe detail objects (preserves order; missing return empty).
        """
        if not external_ids:
            return []
        ids_param = ",".join(str(i) for i in external_ids)
        url = f"{RECIPE_DETAIL_BASE}/recipes?recipeIds={ids_param}&api-version={API_V1}"
        response = self._client.get(
            url,
            headers={
                "Accept": "application/json",
                "Ocp-Apim-Subscription-Key": self._api_key,
            },
        )
        response.raise_for_status()
        data = response.json()
        recipes = []
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    recipes.append(RecipeDetail.from_dict(item))
        return recipes

    def close(self) -> None:
        """Close the HTTP client."""
        self._client.close()

    def __enter__(self) -> "CoopSyncClient":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()