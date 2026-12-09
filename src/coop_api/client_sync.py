"""Synchronous HTTP client for Coop API (for MCP server)."""

import time
from typing import Any

import httpx

from .config import (
    API_V1,
    API_V2,
    DEFAULT_SUB_KEY,
    GLOBAL_SEARCH_SUB_KEY,
    GLOBAL_SEARCH_URL,
    HTTP_TIMEOUT,
    MAX_QUERY_LENGTH,
    MAX_RETRIES,
    RECIPE_DETAIL_BASE,
    RECIPE_SEARCH_URL,
    RETRY_BACKOFF_SECONDS,
)
from .exceptions import CoopAPIError, CoopAuthError, CoopConnectionError, CoopNotFoundError
from .models import (
    GlobalSearchRequestBody,
    GlobalSearchResponse,
    RecipeDetail,
    RecipeSearchResult,
)

_LOGGER = None  # Will be set by consumer


class CoopSyncClient:
    """Sync API client for Coop recipe search and detail endpoints.

    Public endpoints - no session cookie required.
    """

    def __init__(self, api_key: str) -> None:
        """Initialize the API client with subscription key."""
        if not api_key:
            raise CoopAPIError("COOP_SUBSCRIPTION_KEY is not set")
        self._api_key = api_key
        self._client = httpx.Client(timeout=HTTP_TIMEOUT)

    @property
    def api_url(self) -> str:
        return f"{RECIPE_SEARCH_URL}?api-version={API_V1}&direct=false"

    def _get_headers(self) -> dict[str, str]:
        """Get headers for recipe API requests (public, subscription key only)."""
        return {
            "Ocp-Apim-Subscription-Key": DEFAULT_SUB_KEY,
            "Accept": "application/json",
            "User-Agent": "coopapp-ios-7.34",
        }

    def search(
        self,
        query: str | None = None,
        ingredients: list[str] | None = None,
        category: str | None = None,
        limit: int | None = None,
    ) -> RecipeSearchResult:
        """Search recipes, optionally with free text and/or filters.

        Public endpoint - does not require session cookie.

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
                        "Ocp-Apim-Subscription-Key": DEFAULT_SUB_KEY,
                        "User-Agent": "coopapp-ios-7.34",
                    },
                )
                if response.status_code == 401:
                    raise CoopAuthError("Authentication required for this endpoint")
                if response.status_code == 404:
                    raise CoopNotFoundError("Recipe search not found")
                if response.status_code >= 400:
                    raise CoopAPIError(f"API error {response.status_code}: {response.text}")
                return response.json()  # type: ignore[no-any-return]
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

        Public endpoint - does not require session cookie.

        Args:
            recipe_id: The numeric externalId of the recipe (not the search result id).

        Returns:
            Full recipe detail with recipePart, ingredients, cookingInstructions, etc.
        """
        url = f"{RECIPE_DETAIL_BASE}/recipes/{recipe_id}?api-version={API_V1}"
        try:
            response = self._client.get(
                url,
                headers=self._get_headers(),
            )
        except httpx.HTTPError as e:
            raise CoopConnectionError(f"Coop API request failed: {e}") from e

        if response.status_code == 401:
            raise CoopAuthError("Authentication required for this endpoint")
        if response.status_code == 404:
            raise CoopNotFoundError(f"Recipe {recipe_id} not found")
        if response.status_code >= 400:
            raise CoopAPIError(f"API error {response.status_code}: {response.text}")
        return RecipeDetail.from_dict(response.json())

    def get_recipes_by_external_ids(self, external_ids: list[int | str]) -> list[RecipeDetail]:
        """Get multiple recipes by their external IDs in one request.

        Public endpoint - does not require session cookie.

        Args:
            external_ids: List of numeric externalIds of recipes.

        Returns:
            List of full recipe detail objects (preserves order; missing return empty).
        """
        if not external_ids:
            return []
        ids_param = ",".join(str(i) for i in external_ids)
        url = f"{RECIPE_DETAIL_BASE}/recipes?recipeIds={ids_param}&api-version={API_V1}"
        try:
            response = self._client.get(
                url,
                headers=self._get_headers(),
            )
        except httpx.HTTPError as e:
            raise CoopConnectionError(f"Coop API request failed: {e}") from e

        if response.status_code == 401:
            raise CoopAuthError("Authentication required for this endpoint")
        if response.status_code >= 400:
            raise CoopAPIError(f"API error {response.status_code}: {response.text}")

        data = response.json()
        recipes = []
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    recipes.append(RecipeDetail.from_dict(item))
        return recipes

    def global_search(
        self,
        query: str = "",
        store: str = "253000",
        results_take: int = 4,
        stores_take: int = 4,
        editorial_take: int = 4,
        pointshop_take: int = 6,
        recipes_take: int = 5,
        recipes_is_food_box: bool = False,
    ) -> GlobalSearchResponse:
        """Global search across products, recipes, and articles.

        Public endpoint - does not require session cookie.
        """
        body = GlobalSearchRequestBody.build(
            query=query,
            results_take=results_take,
            stores_take=stores_take,
            editorial_take=editorial_take,
            pointshop_take=pointshop_take,
            recipes_take=recipes_take,
            recipes_is_food_box=recipes_is_food_box,
        )
        body.custom_data["store"] = store

        response = self._client.post(
            f"{GLOBAL_SEARCH_URL}?api-version={API_V2}&store={store}&device=desktop&direct=true",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "sv-SE,sv;q=0.9",
                "Origin": "https://www.coop.se",
                "Referer": "https://www.coop.se/",
                "Ocp-Apim-Subscription-Key": GLOBAL_SEARCH_SUB_KEY,
                "User-Agent": "coopapp-ios-7.34",
            },
            json=body.to_dict(),
        )
        if response.status_code >= 400:
            raise CoopAPIError(f"API error {response.status_code}: {response.text}")
        return GlobalSearchResponse.from_dict(response.json())

    def close(self) -> None:
        """Close the HTTP client."""
        self._client.close()

    def __enter__(self) -> "CoopSyncClient":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object | None,
    ) -> None:
        self.close()
