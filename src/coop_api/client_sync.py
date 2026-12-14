"""Synchronous HTTP client for Coop API (for MCP server)."""

import time
from typing import Any

import httpx

from .config import (
    API_V1,
    API_V2,
    ARTICLE_BASE,
    DEFAULT_SUB_KEY,
    GLOBAL_SEARCH_SUB_KEY,
    GLOBAL_SEARCH_URL,
    HTTP_TIMEOUT,
    MAX_QUERY_LENGTH,
    MAX_RETRIES,
    PERSONALIZATION_BASE,
    RECIPE_DETAIL_BASE,
    RECIPE_SEARCH_URL,
    RETRY_BACKOFF_SECONDS,
    STORE_BASE,
    STORE_SUB_KEY,
)
from .exceptions import CoopAPIError, CoopAuthError, CoopConnectionError, CoopNotFoundError
from .models import (
    ArticleSustainability,
    AutocompleteResult,
    GlobalSearchRequestBody,
    GlobalSearchResponse,
    RecipeComment,
    RecipeDetail,
    RecipeRating,
    RecipeSearchResult,
    SearchEntity,
    SearchResultsPage,
    Store,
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

    def _get_public(self, url: str, *, store_key: bool = False) -> Any:
        headers = {**self._get_headers(), "Ocp-Apim-Subscription-Key": STORE_SUB_KEY if store_key else DEFAULT_SUB_KEY}
        try:
            r = self._client.get(url, headers=headers)
        except httpx.HTTPError as e:
            raise CoopConnectionError(str(e)) from e
        if r.status_code == 404:
            raise CoopNotFoundError(url)
        if r.status_code >= 400:
            raise CoopAPIError(f"API error {r.status_code}: {r.text}")
        return r.json()

    def _post_public(self, url: str, payload: Any) -> Any:
        try:
            r = self._client.post(url, json=payload, headers={**self._get_headers(), "Content-Type": "application/json"})
        except httpx.HTTPError as e:
            raise CoopConnectionError(str(e)) from e
        if r.status_code == 404:
            raise CoopNotFoundError(url)
        if r.status_code >= 400:
            raise CoopAPIError(f"API error {r.status_code}: {r.text}")
        return r.json()

    def get_stores_by_coordinates(self, latitude: float, longitude: float, *, limit: int | None = None) -> list[Store]:
        import math

        data = self._get_public(f"{STORE_BASE}/stores/map?conceptIds=12,6,95&invertFilter=true&api-version={API_V2}", store_key=True)
        rows = data if isinstance(data, list) else data.get("stores") or [] if isinstance(data, dict) else []
        out = []
        for s in rows:
            if not isinstance(s, dict):
                continue
            st = Store.from_dict(s)
            if st.latitude or st.longitude:
                dlat, dlon = math.radians(st.latitude - latitude), math.radians(st.longitude - longitude)
                a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(latitude)) * math.cos(math.radians(st.latitude)) * math.sin(dlon / 2) ** 2
                st.distance_km = 6371 * 2 * math.asin(min(1.0, math.sqrt(a)))
            out.append(st)
        out.sort(key=lambda x: x.distance_km if x.distance_km is not None else float("inf"))
        return out[:limit] if limit else out

    def get_store_info_sync(self, ledger: str | int) -> dict[str, Any]:
        return self._get_public(f"{STORE_BASE}/stores/{ledger}?api-version={API_V1}", store_key=True)  # type: ignore[no-any-return]

    def search_products_loop(self, query: str, *, store_id: str | int | None = None, page: int = 0, take: int = 20, quick_search: bool = False) -> SearchResultsPage:
        # No store -> upstream 404 (live); default online store. `direct`, not `quickSearch`.
        params = f"?api-version={API_V2}&store={store_id or '253000'}" + ("&direct=true" if quick_search else "")
        data = self._post_public(f"{PERSONALIZATION_BASE}/search/products{params}", {"query": query, "resultsOptions": {"skip": page * take, "take": take}, "relatedResultsOptions": {"skip": 0, "take": 16}})
        return SearchResultsPage.from_dict(data if isinstance(data, dict) else {})

    def search_stores_loop(self, query: str, *, take: int = 4) -> SearchResultsPage:
        body = {"session": {}, "user": {"active_consent_accepted": True}, "query": query, "resultsOptions": {"skip": 0, "take": take}}
        data = self._post_public(f"{PERSONALIZATION_BASE}/search/stores?api-version={API_V2}", body)
        return SearchResultsPage.from_dict(data if isinstance(data, dict) else {})

    def autocomplete(self, query: str, *, take: int = 5) -> AutocompleteResult:
        data = self._post_public(
            f"{PERSONALIZATION_BASE}/search/auto-complete?api-version={API_V2}", {"session": {}, "user": {"active_consent_accepted": True}, "query": query, "resultsOptions": {"skip": 0, "take": take}}
        )
        return AutocompleteResult.from_dict(data if isinstance(data, dict) else {})

    def search_entities_by_id(self, ids: list[str | int], *, store_id: str | int | None = None) -> list[SearchEntity]:
        params = f"?api-version={API_V2}&store={store_id or '253000'}"
        data = self._post_public(f"{PERSONALIZATION_BASE}/search/entities/by-id{params}", list(ids))
        r = data.get("results") if isinstance(data, dict) else None
        items = (r or {}).get("items") or [] if isinstance(r, dict) else []
        return [SearchEntity.from_dict(x) for x in items if isinstance(x, dict)]

    def get_article_sustainability(self, article_id: str | int) -> ArticleSustainability:
        data = self._get_public(f"{ARTICLE_BASE}/search/articles/sustainability/{article_id}?api-version={API_V1}")
        return ArticleSustainability.from_dict(data if isinstance(data, dict) else {}, str(article_id))

    def get_recipe_rating(self, recipe_id: str | int) -> RecipeRating:
        data = self._get_public(f"{RECIPE_DETAIL_BASE}/recipes/{recipe_id}/rating?api-version={API_V1}")
        return RecipeRating.from_dict(data if isinstance(data, dict) else {})

    def get_recipe_comments(self, recipe_id: str | int) -> list[RecipeComment]:
        data = self._get_public(f"{RECIPE_DETAIL_BASE}/recipes/{recipe_id}/comments?api-version={API_V1}")
        rows = data if isinstance(data, list) else (data.get("comments") or []) if isinstance(data, dict) else []
        return [RecipeComment.from_dict(x) for x in rows if isinstance(x, dict)]

    def get_recipe_categories(self) -> Any:
        return self._get_public(f"{RECIPE_DETAIL_BASE}/categories?api-version={API_V1}")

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
