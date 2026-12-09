"""Async HTTP client for Coop API (for Home Assistant)."""

from __future__ import annotations

import asyncio
import logging
import urllib.parse
from datetime import datetime, timedelta, timezone
from typing import Any

import aiohttp

from .config import (
    API_BASE,
    API_V1,
    API_V2,
    API_V3,
    API_V4,
    DEFAULT_SUB_KEY,
    GLOBAL_SEARCH_SUB_KEY,
    GLOBAL_SEARCH_URL,
    OFFERS_BASE,
    PERSONAL_OFFERS_BASE,
    RECEIPT_SUB_KEY,
    RECIPE_DETAIL_BASE,
    RECIPE_SEARCH_URL,
    SHOPPING_LIST_BASE,
    STORE_BASE,
    STORE_SUB_KEY,
    TOKEN_URL,
)
from .exceptions import CoopAPIError, CoopAuthError, CoopConnectionError, CoopNotFoundError
from .models import (
    GlobalSearchRequestBody,
    GlobalSearchResponse,
    LoyaltyBalance,
    LoyaltySummary,
    LoyaltyTimeline,
    PersonalOffer,
    PurchaseHistory,
    RecipeDetail,
    RecipeSearchResult,
    ShoppingList,
    Store,
    StoreInfo,
)

_LOGGER = logging.getLogger(__name__)


class CoopAsyncClient:
    """Async API client for interacting with Coop Sverige endpoints."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        session_cookie: str = "",
        subscription_key: str | None = None,
    ) -> None:
        """Initialize the API client.

        Args:
            session: aiohttp client session
            session_cookie: Session cookie for authenticated endpoints (optional for public APIs)
            subscription_key: Subscription key for API access (defaults to DEFAULT_SUB_KEY)
        """
        self.session = session
        self._session_cookie = session_cookie
        self._sub_key = (
            subscription_key.strip()
            if (subscription_key and isinstance(subscription_key, str) and subscription_key.strip())
            else DEFAULT_SUB_KEY
        )
        self._access_token: str | None = None
        self._token_expires: datetime = datetime.now(tz=timezone.utc)
        self._closed = False
        self._token_lock = asyncio.Lock()
        self._token_refresh_in_progress = False

    async def close(self) -> None:
        """Close the underlying session if we own it."""
        if not self._closed:
            await self.session.close()
            self._closed = True

    async def __aenter__(self) -> CoopAsyncClient:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object | None,
    ) -> None:
        await self.close()

    def _get_sub_key_for_url(self, url: str) -> str:
        """Return the correct subscription key based on target API domain and path."""
        if "/digital/shoppinglist" in url:
            return RECEIPT_SUB_KEY
        if "/external/store" in url:
            return STORE_SUB_KEY
        if "/personalization/search/recipes" in url or "/external/recipe" in url:
            return DEFAULT_SUB_KEY
        if "/digital/personaloffers" in url:
            return DEFAULT_SUB_KEY
        if "/dke/offers" in url:
            return DEFAULT_SUB_KEY
        if "/loyalty" in url:
            return DEFAULT_SUB_KEY
        return self._sub_key

    async def _async_refresh_token(self) -> None:
        """Get a new access token using the session cookie.

        Uses a lock to prevent concurrent token refreshes (thundering herd).
        """
        async with self._token_lock:
            # Double-check after acquiring lock
            if self._access_token and datetime.now(
                tz=timezone.utc
            ) < self._token_expires - timedelta(minutes=5):
                return

            if not self._session_cookie:
                raise CoopAuthError("Session cookie required for token refresh")

            try:
                headers = {
                    "Cookie": f".AspNetCore.Cookies={self._session_cookie}",
                    "Accept": "application/json",
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"
                    ),
                }
                async with self.session.get(
                    TOKEN_URL,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=15),
                ) as resp:
                    if resp.status == 401:
                        raise CoopAuthError("Invalid session cookie")

                    if resp.status != 200:
                        text = await resp.text()
                        raise CoopAPIError(f"Token fetch failed: {resp.status} — {text}")

                    result = await resp.json()
                    self._access_token = result.get("token") or result.get("access_token")
                    if not self._access_token:
                        raise CoopAPIError(f"No token found in response: {result}")

                    expires_str = result.get("expires") or result.get("expires_in")
                    if expires_str:
                        if isinstance(expires_str, (int, float)):
                            self._token_expires = datetime.now(tz=timezone.utc) + timedelta(
                                seconds=expires_str
                            )
                        else:
                            try:
                                self._token_expires = datetime.fromisoformat(str(expires_str))
                            except (ValueError, TypeError):
                                self._token_expires = datetime.now(tz=timezone.utc) + timedelta(hours=1)
                    else:
                        self._token_expires = datetime.now(tz=timezone.utc) + timedelta(
                            hours=1
                        )

                    _LOGGER.debug("Token refreshed, expires at %s", self._token_expires)

            except aiohttp.ClientError as e:
                raise CoopConnectionError(f"Connection error: {e}") from e
            except Exception as e:
                if isinstance(e, (CoopAuthError, CoopAPIError)):
                    raise
                raise CoopAPIError(f"Failed to get token: {e}") from e

    async def _api_request_public(
        self, method: str, url: str, **kwargs: Any
    ) -> Any:
        """Make a public request to the Coop API (no auth token required).

        Uses only subscription key header. For recipe endpoints and other public APIs.
        """
        sub_key = self._get_sub_key_for_url(url)
        headers = kwargs.get("headers", {})

        headers.update(
            {
                "Ocp-Apim-Subscription-Key": sub_key,
                "Accept": "application/json",
            }
        )
        if "proxy.api.coop.se" in url:
            headers["User-Agent"] = "coopapp-ios-7.34"
        kwargs["headers"] = headers

        try:
            async with self.session.request(
                method, url, timeout=aiohttp.ClientTimeout(total=15), **kwargs
            ) as resp:
                if resp.status == 401:
                    raise CoopAuthError("Authentication required for this endpoint")
                if resp.status == 404:
                    raise CoopNotFoundError(f"Resource not found: {url}")
                if resp.status >= 400:
                    text = await resp.text()
                    raise CoopAPIError(f"API error {resp.status}: {text}")

                return await resp.json()

        except aiohttp.ClientError as e:
            raise CoopConnectionError(f"Connection error: {e}") from e

    async def _api_request(
        self, method: str, url: str, **kwargs: Any
    ) -> Any:
        """Make an authorized request to the Coop API.

        Requires valid session cookie for token authentication.
        """
        await self._async_refresh_token()

        sub_key = self._get_sub_key_for_url(url)
        headers = kwargs.get("headers", {})

        # Use Coop app User-Agent for proxy API calls only
        headers.update(
            {
                "Authorization": f"Bearer {self._access_token}",
                "Ocp-Apim-Subscription-Key": sub_key,
                "Accept": "application/json",
            }
        )
        if "proxy.api.coop.se" in url:
            headers["User-Agent"] = "coopapp-ios-7.34"
        kwargs["headers"] = headers

        try:
            async with self.session.request(
                method, url, timeout=aiohttp.ClientTimeout(total=15), **kwargs
            ) as resp:
                if resp.status == 401:
                    await self._async_refresh_token()
                    headers["Authorization"] = f"Bearer {self._access_token}"
                    async with self.session.request(
                        method, url, timeout=aiohttp.ClientTimeout(total=15), **kwargs
                    ) as retry_resp:
                        return await self._parse_response(retry_resp)

                return await self._parse_response(resp)

        except aiohttp.ClientError as e:
            raise CoopConnectionError(f"Connection error: {e}") from e
        except Exception as e:
            if isinstance(e, CoopAPIError):
                raise
            raise CoopAPIError(f"API request failed: {e}") from e

    async def _parse_response(self, resp: aiohttp.ClientResponse) -> Any:
        """Parse HTTP response and handle potential errors or empty bodies."""
        if resp.status in (200, 201):
            content_type = resp.headers.get("Content-Type", "")
            if "application/json" in content_type:
                return await resp.json()
            text = await resp.text()
            return text if text else {}
        elif resp.status == 204:
            return {}

        text = await resp.text()
        raise CoopAPIError(f"API error {resp.status}: {text}", status_code=resp.status, response_body=text)

    # --- Loyalty / Bonus API ---

    async def get_loyalty_balance(self) -> LoyaltyBalance:
        """Fetch loyalty points balance."""
        data = await self._api_request(
            "GET", f"{API_BASE}/account/points/balance?api-version={API_V3}"
        )
        return LoyaltyBalance.from_dict(data)

    async def get_loyalty_summary_yearly(self) -> LoyaltySummary:
        """Fetch yearly loyalty points summary."""
        data = await self._api_request(
            "GET", f"{API_BASE}/account/points/summary/yearly?api-version={API_V4}"
        )
        return LoyaltySummary.from_dict(data)

    async def get_loyalty_timeline(self) -> LoyaltyTimeline:
        """Fetch monthly bonus timeline and loyalty ladder progress."""
        data = await self._api_request(
            "GET", f"{API_BASE}/account/points/timeline?api-version={API_V4}"
        )
        return LoyaltyTimeline.from_dict(data)

    # --- Shopping Lists API ---

    async def get_shopping_lists(self) -> list[ShoppingList]:
        """Fetch all shopping lists."""
        data = await self._api_request("GET", f"{SHOPPING_LIST_BASE}?api-version={API_V2}")
        if isinstance(data, list):
            return [ShoppingList.from_dict(item) for item in data if isinstance(item, dict)]
        elif isinstance(data, dict):
            lists = (
                data.get("shoppingLists")
                or data.get("lists")
                or data.get("items")
                or []
            )
            return [ShoppingList.from_dict(item) for item in lists if isinstance(item, dict)]
        return []

    async def create_shopping_list(self, name: str) -> ShoppingList:
        """Create a new empty shopping list."""
        encoded_name = urllib.parse.quote(name)
        data = await self._api_request(
            "POST", f"{SHOPPING_LIST_BASE}/{encoded_name}?api-version={API_V2}"
        )
        return ShoppingList.from_dict(data)

    async def delete_shopping_list(self, shopping_list_id: str | int) -> dict[str, Any]:
        """Delete an entire shopping list."""
        result = await self._api_request(
            "DELETE", f"{SHOPPING_LIST_BASE}/{shopping_list_id}?api-version={API_V2}"
        )
        return result if isinstance(result, dict) else {}

    async def execute_shopping_list_actions(self, actions: list[dict[str, Any]]) -> Any:
        """Execute action batch on shopping lists."""
        return await self._api_request(
            "POST",
            f"{SHOPPING_LIST_BASE}/execute?api-version={API_V2}",
            json=actions,
        )

    async def add_item_to_shopping_list(
        self,
        shopping_list_id: str | int,
        name: str,
        quantity: str | float | None = None,
        unit: str | None = None,
        placement: str | None = None,
    ) -> Any:
        """Add a new item to a shopping list."""
        product: dict[str, Any] = {
            "name": name,
            "shoppingListID": str(shopping_list_id),
        }
        if quantity is not None:
            product["quantity"] = str(quantity)
        if unit is not None:
            product["unit"] = unit
        if placement is not None:
            product["placement"] = placement

        action = {
            "actionType": 0,
            "shoppingListID": str(shopping_list_id),
            "Products": [product],
        }
        return await self.execute_shopping_list_actions([action])

    async def update_item_in_shopping_list(
        self,
        shopping_list_id: str | int,
        product_id: str | int,
        name: str | None = None,
        quantity: str | float | None = None,
        unit: str | None = None,
        placement: str | None = None,
        is_checked: bool | None = None,
        external_ingredient_id: str | int | None = None,
    ) -> Any:
        """Update an existing item in a shopping list."""
        product: dict[str, Any] = {
            "id": int(product_id) if str(product_id).isdigit() else product_id,
            "shoppingListID": str(shopping_list_id),
        }
        if name is not None:
            product["name"] = name
        if quantity is not None:
            product["quantity"] = str(quantity)
        if unit is not None:
            product["unit"] = unit
        if placement is not None:
            product["placement"] = placement
        if is_checked is not None:
            product["checked"] = bool(is_checked)
        if external_ingredient_id is not None:
            product["externalIngredientID"] = external_ingredient_id

        action = {
            "actionType": 1,
            "shoppingListID": str(shopping_list_id),
            "Products": [product],
        }
        return await self.execute_shopping_list_actions([action])

    async def delete_item_from_shopping_list(
        self,
        shopping_list_id: str | int,
        product_id: str | int | list[str | int],
    ) -> Any:
        """Delete one or more items from a shopping list."""
        if isinstance(product_id, (list, tuple, set)):
            pids = [str(p) for p in product_id]
        else:
            pids = [str(product_id)]

        action = {
            "actionType": 2,
            "shoppingListID": str(shopping_list_id),
            "productIDs": pids,
        }
        return await self.execute_shopping_list_actions([action])

    # --- Personal Offers API ---

    async def get_personal_offers(
        self, store_ledger: str | int | None = None
    ) -> list[PersonalOffer]:
        """Fetch targeted personal member offers."""
        params = [f"api-version={API_V2}", "channels=Coopse", "status=1", "status=3", "status=4"]
        if store_ledger is not None:
            params.append(f"storeList={store_ledger}")
        url = f"{PERSONAL_OFFERS_BASE}/offers?{'&'.join(params)}"
        data = await self._api_request("GET", url)
        offers = []
        if isinstance(data, list):
            offers = data
        elif isinstance(data, dict):
            offers = (
                data.get("offerPropositions")
                or data.get("offers")
                or data.get("personalOffers")
                or data.get("items")
                or []
            )
        return [PersonalOffer.from_dict(o) for o in offers if isinstance(o, dict)]

    async def activate_offer(self, identifier: str) -> dict[str, Any]:
        """Activate a personal offer by its identifier."""
        url = (
            f"{PERSONAL_OFFERS_BASE}/offers/activate/{identifier}"
            f"?api-version={API_V2}&channels=Coopse"
        )
        return await self._api_request("GET", url)  # type: ignore[no-any-return]

    def _build_offer_product(self, offer: PersonalOffer) -> dict[str, Any]:
        """Build a shopping list product row for an offer."""
        offer_data = offer.offer_data
        identifier = offer.identifier
        offer_obj: dict[str, Any] = {}
        if isinstance(offer_data, dict):
            offer_obj = {
                k: v
                for k, v in offer_data.items()
                if k
                in (
                    "AppDisplay",
                    "Display",
                    "ValidityStart",
                    "ValidityEnd",
                    "name",
                    "title",
                )
            }
        product: dict[str, Any] = {"offerIdentifier": str(identifier) if identifier else None}
        if identifier:
            product["offerType"] = "GKE"
            if offer_obj:
                product["offerObject"] = offer_obj
        return product

    async def add_offer_to_shopping_list(
        self,
        shopping_list_id: str | int,
        offer: PersonalOffer,
    ) -> Any:
        """Add an offer to a shopping list as a product row."""
        product = self._build_offer_product(offer)
        if product.get("offerIdentifier") is None:
            raise CoopAPIError("Offer has no identifier")
        action = {
            "actionType": 0,
            "shoppingListID": str(shopping_list_id),
            "Products": [product],
        }
        return await self.execute_shopping_list_actions([action])

    # --- Store & Deals API ---

    async def get_favorite_stores(self) -> list[Store]:
        """Fetch the member's favorite stores.

        Requires authentication (session cookie).
        """
        data = await self._api_request(
            "GET", f"{STORE_BASE}/favorite-stores/me?api-version={API_V1}"
        )
        stores = []
        if isinstance(data, list):
            stores = data
        elif isinstance(data, dict):
            stores = (
                data.get("stores")
                or data.get("favoriteStores")
                or []
            )
        return [Store.from_dict(s) for s in stores if isinstance(s, dict)]

    async def get_stores_by_coordinates(
        self, latitude: float, longitude: float
    ) -> list[Store]:
        """Find nearby stores based on geographical coordinates.

        Public endpoint - does not require session cookie.
        """
        data = await self._api_request_public(
            "GET",
            f"{STORE_BASE}/stores?latitude={latitude}&longitude={longitude}&api-version={API_V3}",
        )
        stores = []
        if isinstance(data, list):
            stores = data
        elif isinstance(data, dict):
            stores = data.get("stores") or data.get("items") or []
        return [Store.from_dict(s) for s in stores if isinstance(s, dict)]

    async def get_store_info(self, ledger_account_number: str | int) -> StoreInfo:
        """Fetch comprehensive store info, services and opening hours.

        Public endpoint - does not require session cookie.
        """
        data = await self._api_request_public(
            "GET", f"{STORE_BASE}/stores/{ledger_account_number}?api-version={API_V3}"
        )
        return StoreInfo.from_dict(data)

    async def get_sorting_groups(
        self, store_ledger_account_number: str | int
    ) -> list[dict[str, Any]]:
        """Fetch campaigns, sorting groups and product deals for a store."""
        url = f"{OFFERS_BASE}/sorting-groups/{store_ledger_account_number}?grouped=true&api-version={API_V3}&clustered=true"
        return await self._api_request("GET", url)  # type: ignore[no-any-return]

    # --- Recipe Search API (public endpoints, no auth required) ---

    async def search_recipes(
        self, query: str = "", categories: list[str] | None = None
    ) -> RecipeSearchResult:
        """Search recipes with optional text query and category filters.

        Public endpoint - does not require session cookie.
        """
        payload = {
            "session": {},
            "user": {
                "dyid": None,
                "active_consent_accepted": True,
                "dyid_server": None,
            },
            "resultsOptions": {
                "facets": [{"attributeName": "categories", "type": "distinct"}]
            },
        }
        if query:
            payload["query"] = query
        if categories:
            payload["filters"] = [{"attributeName": "categories", "values": categories}]

        data = await self._api_request_public("POST", f"{RECIPE_SEARCH_URL}?api-version={API_V1}", json=payload)
        return RecipeSearchResult.from_dict(data)

    async def global_search(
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

        data = await self._api_request_public(
            "POST",
            f"{GLOBAL_SEARCH_URL}?api-version={API_V2}&store={store}&device=desktop&direct=true",
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "sv-SE,sv;q=0.9",
                "Origin": "https://www.coop.se",
                "Referer": "https://www.coop.se/",
                "Ocp-Apim-Subscription-Key": GLOBAL_SEARCH_SUB_KEY,
            },
            json=body.to_dict(),
        )
        return GlobalSearchResponse.from_dict(data)

    async def get_recipe_by_id(self, recipe_id: int | str) -> RecipeDetail:
        """Get a full recipe by its external ID.

        Public endpoint - does not require session cookie.
        """
        url = f"{RECIPE_DETAIL_BASE}/recipes/{recipe_id}?api-version={API_V1}"
        data = await self._api_request_public("GET", url)
        return RecipeDetail.from_dict(data)

    async def get_recipes_by_external_ids(self, external_ids: list[int | str]) -> list[RecipeDetail]:
        """Get multiple recipes by their external IDs in one request.

        Public endpoint - does not require session cookie.
        """
        if not external_ids:
            return []
        ids_param = ",".join(str(i) for i in external_ids)
        url = f"{RECIPE_DETAIL_BASE}/recipes?recipeIds={ids_param}&api-version={API_V1}"
        data = await self._api_request_public("GET", url)
        recipes = []
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    recipes.append(RecipeDetail.from_dict(item))
        return recipes

    # --- Purchase History ---

    async def get_purchase_history(
        self, year: int | None = None, month: int | None = None
    ) -> PurchaseHistory:
        """Fetch monthly purchase and points history."""
        now = datetime.now(timezone.utc)
        target_year = year or now.year
        target_month = month or now.month

        url = f"{API_BASE}/account/points/purchasehistory/{target_year}/{target_month:02d}?api-version={API_V3}"
        data = await self._api_request("GET", url)
        return PurchaseHistory.from_list(data if isinstance(data, list) else [], target_year, target_month)
