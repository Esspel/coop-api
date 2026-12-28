"""Async HTTP client for Coop API (for Home Assistant)."""

from __future__ import annotations

import asyncio
import json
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
    API_V5,
    API_V6,
    API_V7,
    ARTICLE_BASE,
    CUSTOMER_BASE,
    DEFAULT_SUB_KEY,
    GLOBAL_SEARCH_SUB_KEY,
    GLOBAL_SEARCH_URL,
    OFFERS_BASE,
    PERSONAL_OFFERS_BASE,
    PERSONALIZATION_BASE,
    PROFILE_BASE,
    RECEIPT_SUB_KEY,
    RECIPE_DETAIL_BASE,
    RECIPE_SEARCH_URL,
    SHOPPING_LIST_BASE,
    SMART_SHOPPING_LIST_BASE,
    SMART_SHOPPING_LIST_SUB_KEY,
    STORE_BASE,
    STORE_SUB_KEY,
    TOKEN_URL,
)
from .exceptions import CoopAPIError, CoopAuthError, CoopConnectionError, CoopNotFoundError
from .models import (
    ArticleSustainability,
    Associations,
    AutocompleteResult,
    BonusTransactions,
    CampaignPage,
    ConnectedCard,
    Consumption,
    CurrentUser,
    CustomerData,
    Deal,
    ExpiringPoints,
    FavoriteProduct,
    GlobalSearchRequestBody,
    GlobalSearchResponse,
    GroupedRecommendations,
    HealthSummary,
    Household,
    IngredientSuggestion,
    LoyaltyBalance,
    LoyaltySummary,
    LoyaltySummaryPrevious,
    LoyaltyTimeline,
    LoyaltyTransaction,
    MonthlyEarnings,
    PersonalOffer,
    PointsMatrix,
    PurchaseHistory,
    RecipeComment,
    RecipeDetail,
    RecipeRating,
    RecipeSearchResult,
    RecommendationResult,
    SearchEntity,
    SearchResultsPage,
    ShoppingList,
    SmartShoppingListData,
    Store,
    StoreInfo,
    StoreSubPage,
    SuggestedList,
    TimelineSummary,
    UserProfile,
    VoucherDetails,
)

_LOGGER = logging.getLogger(__name__)

_BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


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
        self._sub_key = subscription_key.strip() if (subscription_key and isinstance(subscription_key, str) and subscription_key.strip()) else DEFAULT_SUB_KEY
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
        if "/articleservice" in url:
            return DEFAULT_SUB_KEY
        if "external.api.coop.se/digital/shoppinglist" in url:
            return SMART_SHOPPING_LIST_SUB_KEY
        if "/digital/shoppinglist" in url:
            return RECEIPT_SUB_KEY
        if "/external/store" in url:
            return STORE_SUB_KEY
        if "/personalization" in url or "/digital/profileapi" in url:
            return DEFAULT_SUB_KEY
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
            if self._access_token and datetime.now(tz=timezone.utc) < self._token_expires - timedelta(minutes=5):
                return

            if not self._session_cookie:
                raise CoopAuthError("Session cookie required for token refresh")

            try:
                headers = {
                    "Cookie": f".AspNetCore.Cookies={self._session_cookie}",
                    "Accept": "application/json",
                    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"),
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
                            self._token_expires = datetime.now(tz=timezone.utc) + timedelta(seconds=expires_str)
                        else:
                            try:
                                self._token_expires = datetime.fromisoformat(str(expires_str))
                            except (ValueError, TypeError):
                                self._token_expires = datetime.now(tz=timezone.utc) + timedelta(hours=1)
                    else:
                        self._token_expires = datetime.now(tz=timezone.utc) + timedelta(hours=1)

                    _LOGGER.debug("Token refreshed, expires at %s", self._token_expires)

            except aiohttp.ClientError as e:
                raise CoopConnectionError(f"Connection error: {e}") from e
            except Exception as e:
                if isinstance(e, (CoopAuthError, CoopAPIError)):
                    raise
                raise CoopAPIError(f"Failed to get token: {e}") from e

    async def _api_request_public(self, method: str, url: str, **kwargs: Any) -> Any:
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
        # Cloudflare 1010 blocks Python/aiohttp default UA; proxy needs the iOS app UA.
        if "proxy.api.coop.se" in url:
            headers["User-Agent"] = "coopapp-ios-7.34"
        elif "User-Agent" not in headers:
            headers["User-Agent"] = _BROWSER_UA
        kwargs["headers"] = headers

        try:
            async with self.session.request(method, url, timeout=aiohttp.ClientTimeout(total=15), **kwargs) as resp:
                if resp.status == 401:
                    raise CoopAuthError("Authentication required for this endpoint")
                if resp.status == 404:
                    raise CoopNotFoundError(f"Resource not found: {url}")
                if resp.status >= 400:
                    text = await resp.text()
                    raise CoopAPIError(f"API error {resp.status}: {text}")

                # Some 200s carry an empty body or a non-JSON mimetype
                # (e.g. entities/by-attribute answers 200 with no body);
                # resp.json() would raise ContentTypeError there.
                return await self._read_body(resp)

        except aiohttp.ClientError as e:
            raise CoopConnectionError(f"Connection error: {e}") from e

    async def _api_request(self, method: str, url: str, **kwargs: Any) -> Any:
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
        elif "User-Agent" not in headers:
            headers["User-Agent"] = _BROWSER_UA
        kwargs["headers"] = headers

        try:
            async with self.session.request(method, url, timeout=aiohttp.ClientTimeout(total=15), **kwargs) as resp:
                if resp.status == 401:
                    # Force a fresh token: _async_refresh_token would
                    # otherwise keep the still-unexpired token that just
                    # got rejected and retry with the same credentials.
                    self._access_token = None
                    self._token_expires = datetime.now(tz=timezone.utc)
                    await self._async_refresh_token()
                    headers["Authorization"] = f"Bearer {self._access_token}"
                    async with self.session.request(method, url, timeout=aiohttp.ClientTimeout(total=15), **kwargs) as retry_resp:
                        return await self._parse_response(retry_resp)

                return await self._parse_response(resp)

        except aiohttp.ClientError as e:
            raise CoopConnectionError(f"Connection error: {e}") from e
        except Exception as e:
            if isinstance(e, CoopAPIError):
                raise
            raise CoopAPIError(f"API request failed: {e}") from e

    @staticmethod
    async def _read_body(resp: aiohttp.ClientResponse) -> Any:
        """JSON body, tolerating empty/non-JSON 200 bodies (-> {} / text)."""
        try:
            return await resp.json()
        except (ValueError, aiohttp.ClientError):
            text = await resp.text()
            if not text.strip():
                return {}
            try:
                return json.loads(text)
            except ValueError:
                return text

    async def _parse_response(self, resp: aiohttp.ClientResponse) -> Any:
        """Parse HTTP response and handle potential errors or empty bodies."""
        if resp.status in (200, 201):
            content_type = resp.headers.get("Content-Type", "")
            if "application/json" in content_type:
                return await self._read_body(resp)
            text = await resp.text()
            return text if text else {}
        elif resp.status == 204:
            return {}

        text = await resp.text()
        raise CoopAPIError(f"API error {resp.status}: {text}", status_code=resp.status, response_body=text)

    # --- Loyalty / Bonus API ---

    async def get_loyalty_balance(self) -> LoyaltyBalance:
        """Fetch loyalty points balance."""
        data = await self._api_request("GET", f"{API_BASE}/account/points/balance?api-version={API_V3}")
        return LoyaltyBalance.from_dict(data)

    async def get_loyalty_summary_yearly(self) -> LoyaltySummary:
        """Fetch yearly loyalty points summary."""
        data = await self._api_request("GET", f"{API_BASE}/account/points/summary/yearly?api-version={API_V4}")
        return LoyaltySummary.from_dict(data)

    async def get_loyalty_timeline(self) -> LoyaltyTimeline:
        """Fetch monthly bonus timeline and loyalty ladder progress."""
        data = await self._api_request("GET", f"{API_BASE}/account/points/timeline?api-version={API_V4}")
        return LoyaltyTimeline.from_dict(data)

    async def get_household(self) -> Household:
        data = await self._api_request("GET", f"{API_BASE}/account/membership/household?api-version={API_V1}")
        return Household.from_dict(data if isinstance(data, dict) else {})

    async def get_associations(self) -> Associations:
        data = await self._api_request("GET", f"{API_BASE}/account/membership/associations?api-version={API_V1}")
        return Associations.from_dict(data if isinstance(data, dict) else {})

    async def get_eligible_for_points(self) -> bool:
        data = await self._api_request("GET", f"{API_BASE}/account/points/eligible?api-version={API_V1}")
        return bool(data.get("eligibleForPoints")) if isinstance(data, dict) else False

    async def get_points_matrix(self, levels: int = 5) -> PointsMatrix:
        data = await self._api_request("GET", f"{API_BASE}/account/points/matrix?levels={levels}&api-version={API_V3}")
        return PointsMatrix.from_dict(data if isinstance(data, dict) else {})

    async def get_expiring_points(self, year: int) -> list[ExpiringPoints]:
        """Expiring points for one year.

        Upstream ignores the year as a filter (verified live: asking for
        2027 returns 2027-11 through all of 2028, interleaved with
        zero-amount rows), so filter client-side: positive amounts whose
        expiry date falls in the requested year.
        """

        def _amount(v: Any) -> float:
            if isinstance(v, bool):
                return 0.0
            if isinstance(v, (int, float)):
                return float(v)
            if isinstance(v, str) and v.strip():
                try:
                    return float(v.strip().replace(",", "."))
                except ValueError:
                    return 0.0
            return 0.0

        data = await self._api_request("GET", f"{API_BASE}/account/points/expiring/{year}?api-version={API_V1}")
        out: list[ExpiringPoints] = []
        for x in data if isinstance(data, list) else []:
            if not isinstance(x, dict):
                continue
            if _amount(x.get("amount")) <= 0:
                continue
            expiry = str(x.get("expiryDate") or x.get("expiry_date") or "")
            if expiry and not expiry.startswith(str(year)):
                continue
            out.append(ExpiringPoints.from_dict(x))
        return out

    async def get_monthly_earnings(self, year: int, month: int) -> MonthlyEarnings:
        data = await self._api_request("GET", f"{API_BASE}/account/points/monthly-earnings/{year}/{month}?api-version={API_V4}")
        return MonthlyEarnings.from_dict(data if isinstance(data, dict) else {})

    async def get_previous_summary(self) -> LoyaltySummaryPrevious:
        data = await self._api_request("GET", f"{API_BASE}/account/points/summary/previous?api-version={API_V3}")
        return LoyaltySummaryPrevious.from_dict(data if isinstance(data, dict) else {})

    async def get_timeline_summary(self) -> TimelineSummary:
        data = await self._api_request("GET", f"{API_BASE}/account/points/timeline/summary?api-version={API_V4}")
        return TimelineSummary.from_dict(data if isinstance(data, dict) else {})

    async def get_consumption(self) -> Consumption:
        data = await self._api_request("GET", f"{API_BASE}/account/consumption?api-version={API_V1}")
        return Consumption.from_dict(data if isinstance(data, dict) else {})

    async def get_consumption_peer(self) -> Consumption:
        data = await self._api_request("GET", f"{API_BASE}/account/consumption/peer?api-version={API_V1}")
        return Consumption.from_dict(data if isinstance(data, dict) else {})

    async def get_health_summary(self) -> HealthSummary:
        data = await self._api_request("GET", f"{API_BASE}/account/healthsummary?api-version={API_V1}")
        return HealthSummary.from_dict(data if isinstance(data, dict) else {})

    async def get_voucher_details(self, code: str) -> VoucherDetails:
        data = await self._api_request("GET", f"{API_BASE}/account/voucher/details/{urllib.parse.quote(code, safe='')}")
        return VoucherDetails.from_dict(data if isinstance(data, dict) else {})

    async def _transactions(self, *, bonus: bool, from_date: str | None, to_date: str | None, year: int | None, month: int | None, filter_: str, page: int, size: int) -> Any:
        version = API_V4 if bonus else API_V3
        if to_date:
            body: dict[str, Any] = {"from": from_date, "to": to_date, "page": page, "size": size, "filter": filter_}
            url = f"{API_BASE}/account/points/transactions?api-version={version}"
        else:
            body = {"page": page, "size": size, "filter": filter_}
            url = f"{API_BASE}/account/points/transactions/{year}/{month}?api-version={version}"
        return await self._api_request("POST", url, json=body)

    async def get_point_transactions(self, *, from_date: str | None = None, to_date: str | None = None, year: int | None = None, month: int | None = None, page: int = 0, size: int = 5) -> list[LoyaltyTransaction]:
        data = await self._transactions(bonus=False, from_date=from_date, to_date=to_date, year=year, month=month, filter_="POINT_PURCHASE_HISTORY", page=page, size=size)
        return [LoyaltyTransaction.from_dict(x) for x in data if isinstance(x, dict)] if isinstance(data, list) else []

    async def get_point_withdrawals(self, *, from_date: str | None = None, to_date: str | None = None, year: int | None = None, month: int | None = None, page: int = 0, size: int = 5) -> list[LoyaltyTransaction]:
        data = await self._transactions(bonus=False, from_date=from_date, to_date=to_date, year=year, month=month, filter_="POINT_USAGES", page=page, size=size)
        return [LoyaltyTransaction.from_dict(x) for x in data if isinstance(x, dict)] if isinstance(data, list) else []

    async def get_bonus_transactions(self, *, from_date: str | None = None, to_date: str | None = None, year: int | None = None, month: int | None = None, page: int = 0, size: int = 5) -> BonusTransactions:
        # Live: bonus by-dates (POST /transactions v4) returns 404; month endpoint v4 works.
        if to_date and not (year and month):
            raise CoopAPIError("Bonus transactions by date range not available (404 live); use year/month")
        data = await self._transactions(bonus=True, from_date=from_date, to_date=None, year=year, month=month, filter_="POINT_PURCHASE_HISTORY", page=page, size=size)
        return BonusTransactions.from_dict(data if isinstance(data, dict) else {})

    async def purchase_offer(self, offer_id: str | int, payload: dict[str, Any] | None = None) -> Any:
        return await self._api_request("POST", f"{API_BASE}/account/voucher/purchase/{offer_id}", json=payload or {})

    async def add_household_member(self, social_security_number: str) -> Any:
        return await self._api_request("POST", f"{API_BASE}/account/membership/household?api-version={API_V1}", json={"socialSecurityNumber": social_security_number})

    async def get_connected_cards(self) -> list[ConnectedCard]:
        data = await self._api_request("GET", f"{API_BASE}/account/membership/connected-cards?api-version={API_V1}")
        return [ConnectedCard.from_dict(x) for x in data if isinstance(x, dict)] if isinstance(data, list) else []

    async def add_connected_card(self, payload: dict[str, Any]) -> Any:
        return await self._api_request("POST", f"{API_BASE}/account/membership/connected-cards?api-version={API_V1}", json=payload)

    async def delete_connected_card(self, card_id: str | int) -> Any:
        return await self._api_request("DELETE", f"{API_BASE}/account/membership/connected-cards/{card_id}?api-version={API_V1}")

    # --- Shopping Lists API ---

    async def get_shopping_lists(self) -> list[ShoppingList]:
        """Fetch all shopping lists."""
        data = await self._api_request("GET", f"{SHOPPING_LIST_BASE}?api-version={API_V2}")
        if isinstance(data, list):
            return [ShoppingList.from_dict(item) for item in data if isinstance(item, dict)]
        elif isinstance(data, dict):
            lists = data.get("shoppingLists") or data.get("lists") or data.get("items") or []
            return [ShoppingList.from_dict(item) for item in lists if isinstance(item, dict)]
        return []

    async def create_shopping_list(self, name: str) -> ShoppingList:
        """Create a new empty shopping list."""
        encoded_name = urllib.parse.quote(name)
        data = await self._api_request("POST", f"{SHOPPING_LIST_BASE}/{encoded_name}?api-version={API_V2}")
        return ShoppingList.from_dict(data)

    async def delete_shopping_list(self, shopping_list_id: str | int) -> dict[str, Any]:
        """Delete an entire shopping list."""
        result = await self._api_request("DELETE", f"{SHOPPING_LIST_BASE}/{shopping_list_id}?api-version={API_V2}")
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

    async def get_personal_offers(self, store_ledger: str | int | None = None) -> list[PersonalOffer]:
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
            offers = data.get("offerPropositions") or data.get("offers") or data.get("personalOffers") or data.get("items") or []
        return [PersonalOffer.from_dict(o) for o in offers if isinstance(o, dict)]

    async def activate_offer(self, identifier: str) -> dict[str, Any]:
        """Activate a personal offer by its identifier. Web uses PUT (GET 404s)."""
        seg = urllib.parse.quote(str(identifier), safe="")
        url = f"{PERSONAL_OFFERS_BASE}/offers/activate/{seg}?api-version={API_V2}&channels=Coopse"
        return await self._api_request("PUT", url)  # type: ignore[no-any-return]

    def _offer_ref(self, offer: PersonalOffer | Deal) -> tuple[str, str]:
        """Return (offer_type, identifier) for the shopping-list offer endpoint.

        Mirrors coop.se web/app: POST /{listId}/offer/{offerType}:{offerId}
        with no body; the server resolves the offer object itself. The
        legacy proxy /execute shape silently drops offerIdentifier/offerType
        (verified live) and creates empty product rows.

        Personal offers are ADOBE keyed by the numeric offer id
        (offer_data["id"]) — the rows the Coop app creates and counts
        (live-verified 2026-12-28). The hex activation identifier keyed as
        GKE creates rows the app displays as 0 items.
        """
        if isinstance(offer, Deal):
            return offer.offer_type or "DKE", str(offer.campaign_id or offer.id)
        offer_data = getattr(offer, "offer_data", None)
        offer_id = offer_data.get("id") if isinstance(offer_data, dict) else None
        offer_type = getattr(offer, "offer_type", None) or "ADOBE"
        if offer_type == "GKE" and offer_id is not None:
            offer_type = "ADOBE"
        if offer_type == "ADOBE":
            return "ADOBE", str(offer_id if offer_id is not None else offer.identifier)
        return offer_type, str(offer.identifier)

    async def add_offer_to_shopping_list(
        self,
        shopping_list_id: str | int,
        offer: PersonalOffer | Deal,
    ) -> Any:
        """Add an offer (personal offer or store deal) to a shopping list."""
        offer_type, identifier = self._offer_ref(offer)
        if not identifier:
            raise CoopAPIError("Offer has no identifier")
        seg = urllib.parse.quote(f"{offer_type}:{identifier}", safe=":")
        url = f"{SMART_SHOPPING_LIST_BASE}/{urllib.parse.quote(str(shopping_list_id), safe='')}/offer/{seg}?api-version={API_V3}"
        return await self._api_request("POST", url)

    async def add_deal_to_shopping_list(
        self,
        shopping_list_id: str | int,
        deal: Deal,
    ) -> Any:
        """Add a store campaign deal to a shopping list as an offer product."""
        return await self.add_offer_to_shopping_list(shopping_list_id, deal)

    async def remove_offer_from_shopping_list(
        self,
        shopping_list_id: str | int,
        offer_identifier: str,
    ) -> Any:
        """Remove an offer from a shopping list (web: DELETE /{listId}/offer/{offerId})."""
        url = f"{SMART_SHOPPING_LIST_BASE}/{urllib.parse.quote(str(shopping_list_id), safe='')}/offer/{urllib.parse.quote(str(offer_identifier), safe='')}?api-version={API_V3}"
        return await self._api_request("DELETE", url)

    # --- Store & Deals API ---

    async def get_favorite_stores(self) -> list[Store]:
        """Fetch the member's favorite stores.

        Requires authentication (session cookie).
        """
        data = await self._api_request("GET", f"{STORE_BASE}/favorite-stores/me?api-version={API_V1}")
        stores = []
        if isinstance(data, list):
            stores = data
        elif isinstance(data, dict):
            stores = data.get("stores") or data.get("favoriteStores") or []
        return [Store.from_dict(s) for s in stores if isinstance(s, dict)]

    async def get_stores_by_coordinates(self, latitude: float, longitude: float, *, limit: int | None = None) -> list[Store]:
        """Find nearby stores via /stores/map (old lat/lon query returns 404)."""
        import math

        data = await self._api_request_public(
            "GET",
            f"{STORE_BASE}/stores/map?conceptIds=12,6,95&invertFilter=true&api-version={API_V2}",
        )
        rows = data if isinstance(data, list) else (data.get("stores") or []) if isinstance(data, dict) else []
        stores = []
        for s in rows:
            if not isinstance(s, dict):
                continue
            st = Store.from_dict(s)
            if st.latitude or st.longitude:
                dlat, dlon = math.radians(st.latitude - latitude), math.radians(st.longitude - longitude)
                a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(latitude)) * math.cos(math.radians(st.latitude)) * math.sin(dlon / 2) ** 2
                st.distance_km = 6371 * 2 * math.asin(min(1.0, math.sqrt(a)))
            stores.append(st)
        stores.sort(key=lambda x: x.distance_km if x.distance_km is not None else float("inf"))
        return stores[:limit] if limit else stores

    async def get_stores_by_ids(self, store_ids: list[str | int]) -> list[Store]:
        if not store_ids:
            return []
        # Live: storeIds expects internal store ids (517); 6-digit ledgers
        # (182300) belong in ledgerAccountNumbers or silently return [].
        ledgers = [str(i) for i in store_ids if str(i).isdigit() and len(str(i)) == 6]
        internal = [str(i) for i in store_ids if not (str(i).isdigit() and len(str(i)) == 6)]
        rows: list[dict[str, Any]] = []
        for param, values in (("ledgerAccountNumbers", ledgers), ("storeIds", internal)):
            if not values:
                continue
            data = await self._api_request_public("GET", f"{STORE_BASE}/stores?{param}={','.join(values)}&api-version={API_V1}")
            part = data if isinstance(data, list) else data.get("stores") or [] if isinstance(data, dict) else []
            rows.extend(s for s in part if isinstance(s, dict))
        return [Store.from_dict(s) for s in rows]

    async def add_favorite_store(self, ledger_id: str | int) -> Any:
        return await self._api_request("POST", f"{STORE_BASE}/favorite-stores/{ledger_id}?api-version={API_V1}")

    async def remove_favorite_store(self, ledger_id: str | int) -> Any:
        return await self._api_request("DELETE", f"{STORE_BASE}/favorite-stores/{ledger_id}?api-version={API_V1}")

    async def get_store_sub_pages(self, ledger_id: str | int) -> list[StoreSubPage]:
        data = await self._api_request_public("GET", f"{STORE_BASE}/sub-pages/{ledger_id}?api-version={API_V5}")
        rows = data if isinstance(data, list) else (data.get("subPages") or data.get("items") or []) if isinstance(data, dict) else []
        return [StoreSubPage.from_dict(s) for s in rows if isinstance(s, dict)]

    async def get_store_campaign_page(self, name: str) -> CampaignPage | None:
        try:
            data = await self._api_request_public("GET", f"{STORE_BASE}/campaign-pages/{urllib.parse.quote(name, safe='')}?api-version={API_V6}")
        except CoopNotFoundError:
            return None
        return CampaignPage.from_dict(data if isinstance(data, dict) else {})

    async def get_store_info(self, ledger_account_number: str | int, *, include_flyers: bool = False) -> StoreInfo:
        version = API_V7 if include_flyers else API_V3
        suffix = "&includeFlyers=true" if include_flyers else ""
        data = await self._api_request_public("GET", f"{STORE_BASE}/stores/{ledger_account_number}?api-version={version}{suffix}")
        return StoreInfo.from_dict(data)

    async def get_sorting_groups(self, store_ledger_account_number: str | int) -> list[dict[str, Any]]:
        """Fetch campaigns, sorting groups and product deals for a store."""
        url = f"{OFFERS_BASE}/sorting-groups/{store_ledger_account_number}?grouped=true&api-version={API_V3}&clustered=true"
        return await self._api_request("GET", url)  # type: ignore[no-any-return]

    # --- Recipe Search API (public endpoints, no auth required) ---

    async def search_recipes(self, query: str = "", categories: list[str] | None = None) -> RecipeSearchResult:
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
            "resultsOptions": {"facets": [{"attributeName": "categories", "type": "distinct"}]},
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

    # --- Profile API ---

    async def get_profile(self) -> UserProfile | None:
        """Profile, or None only when upstream says there is none (404).

        Auth/transport failures must surface instead of masquerading as
        an empty profile.
        """
        try:
            data = await self._api_request("GET", f"{PROFILE_BASE}/v1/profile?api-version={API_V1}")
        except CoopNotFoundError:
            return None
        except CoopAPIError as e:
            if e.status_code == 404:
                return None
            raise
        return UserProfile.from_dict(data if isinstance(data, dict) else {})

    async def create_default_profile(self) -> UserProfile:
        data = await self._api_request("POST", f"{PROFILE_BASE}/v1/profile?api-version={API_V1}")
        return UserProfile.from_dict(data if isinstance(data, dict) else {})

    async def update_profile(self, payload: dict[str, Any]) -> UserProfile:
        data = await self._api_request("PATCH", f"{PROFILE_BASE}/v1/profile?api-version={API_V1}", json=payload)
        return UserProfile.from_dict(data if isinstance(data, dict) else {})

    async def get_favorite_products(self) -> list[FavoriteProduct]:
        data = await self._api_request("GET", f"{PROFILE_BASE}/v1/profile/favorite-products?api-version={API_V1}")
        rows = data if isinstance(data, list) else []
        return [FavoriteProduct.from_dict(x) for x in rows if isinstance(x, (dict, str, int))]

    async def add_favorite_product(self, product_id: str | int) -> Any:
        return await self._api_request("PATCH", f"{PROFILE_BASE}/v1/profile/favorite-products?api-version={API_V1}", json={"productId": product_id})

    async def remove_favorite_product(self, product_id: str | int) -> Any:
        return await self._api_request("DELETE", f"{PROFILE_BASE}/v1/profile/favorite-products/{product_id}?api-version={API_V1}")

    async def get_current_user(self) -> CurrentUser:
        """www SPA current-user endpoint, authenticated by session cookie.

        Live-verified 2026-12-28: the endpoint ignores the Bearer token
        used for the external APIs — Bearer-only requests get 204 (empty)
        even with a valid token, while Cookie-only requests get
        200 {id, medmeraId, firstName, lastName, email}. Sending the
        cookie (and no Authorization/subscription-key headers) is
        therefore required here.
        """
        if not self._session_cookie:
            raise CoopAuthError("Session cookie required for current user")
        headers = {
            "Cookie": f".AspNetCore.Cookies={self._session_cookie}",
            "Accept": "application/json",
            "User-Agent": _BROWSER_UA,
        }
        try:
            async with self.session.get(
                "https://www.coop.se/api/userprofile/currentuser",
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status == 401:
                    raise CoopAuthError("Invalid session cookie (current user)")
                if resp.status == 204:
                    raise CoopAuthError("Session cookie not accepted by www currentuser endpoint")
                if resp.status >= 400:
                    text = await resp.text()
                    raise CoopAPIError(f"API error {resp.status}: {text}", status_code=resp.status, response_body=text)
                data = await resp.json()
        except aiohttp.ClientError as e:
            raise CoopConnectionError(f"Connection error: {e}") from e
        return CurrentUser.from_dict(data if isinstance(data, dict) else {})

    async def get_customer_data(self) -> CustomerData:
        """Own customer record (addresses, engagements incl. MEMBERSHIP
        association + validFrom, household). Live-verified 2026-12-28 with
        the spa token + default subscription key. Serialized output
        redacts socialSecurityNumber (see CustomerData.to_dict)."""
        data = await self._api_request("GET", f"{CUSTOMER_BASE}/customer/data/me?api-version={API_V1}")
        return CustomerData.from_dict(data if isinstance(data, dict) else {})

    # --- Smart Shopping List (external, v3) ---

    async def get_smart_shopping_lists(self) -> SmartShoppingListData:
        data = await self._api_request("GET", f"{SMART_SHOPPING_LIST_BASE}?api-version={API_V3}")
        return SmartShoppingListData.from_dict(data if isinstance(data, dict) else {})

    async def get_suggested_list(self) -> SuggestedList:
        data = await self._api_request("GET", f"{SMART_SHOPPING_LIST_BASE}/suggested-list?api-version={API_V3}")
        return SuggestedList.from_dict(data if isinstance(data, dict) else {})

    @staticmethod
    def _sanitize_product_rows(products: Any) -> list[dict[str, Any]]:
        """Strip null-valued keys from product rows.

        Rows taken verbatim from get_suggested_list carry ``id: null``
        (amount/unit/ean also null); upstream rejects the whole request
        (400 "could not be converted") or silently drops such rows.
        Minimal {name, placement} rows are accepted (live-verified).
        """
        out: list[dict[str, Any]] = []
        for row in products if isinstance(products, list) else []:
            if not isinstance(row, dict):
                continue
            clean: dict[str, Any] = {}
            for k, v in row.items():
                if v is None:
                    continue
                if k == "quantity" and isinstance(v, float) and v.is_integer():
                    v = str(int(v))
                elif k == "quantity" and isinstance(v, (int, float)):
                    v = str(v)
                clean[k] = v
            if clean.get("name"):
                out.append(clean)
        return out

    async def save_suggested_list(self, name: str, products: list[dict[str, Any]]) -> Any:
        clean = self._sanitize_product_rows(products)
        if products and not clean:
            raise CoopAPIError("save_suggested_list: no usable products (every row lacks a name)")
        return await self._api_request("POST", f"{SMART_SHOPPING_LIST_BASE}/suggested-list?api-version={API_V3}", json={"name": name, "products": clean})

    async def search_ingredients(self, name: str) -> list[IngredientSuggestion]:
        data = await self._api_request("GET", f"{SMART_SHOPPING_LIST_BASE}/ingredients/{urllib.parse.quote(name, safe='')}?api-version={API_V3}")
        return [IngredientSuggestion.from_dict(x) for x in data if isinstance(x, dict)] if isinstance(data, list) else []

    async def get_grouped_recommendations(self, amount: int = 150) -> GroupedRecommendations:
        data = await self._api_request("GET", f"{SMART_SHOPPING_LIST_BASE}/recommendations/grouped?amount={amount}&api-version={API_V3}")
        return GroupedRecommendations.from_dict(data if isinstance(data, dict) else {})

    async def get_smart_shopping_list(self, list_id: str | int) -> Any:
        return await self._api_request("GET", f"{SMART_SHOPPING_LIST_BASE}/{urllib.parse.quote(str(list_id), safe='')}?api-version={API_V3}")

    async def rename_smart_shopping_list(self, list_id: str | int, name: str) -> Any:
        return await self._api_request("PUT", f"{SMART_SHOPPING_LIST_BASE}/{urllib.parse.quote(str(list_id), safe='')}/{urllib.parse.quote(name, safe='')}/?api-version={API_V3}")

    async def add_recipe_to_smart_list(self, list_id: str | int, recipe_id: str | int, ingredients: Any = None) -> Any:
        """Add a recipe to a smart list. Body must be ProductRequest[]:
        an empty JSON array (not {} / null) when no ingredient rows are
        given — {} fails upstream deserialization (400), null fails with
        415 (both live-verified)."""
        if ingredients is None:
            rows: list[dict[str, Any]] = []
        elif isinstance(ingredients, dict):
            rows = self._sanitize_product_rows([ingredients]) if ingredients else []
        elif isinstance(ingredients, (list, tuple)):
            rows = self._sanitize_product_rows(list(ingredients))
        else:
            raise CoopAPIError(f"ingredients must be a list of product rows, got {type(ingredients).__name__}")
        seg_list = urllib.parse.quote(str(list_id), safe="")
        seg_recipe = urllib.parse.quote(str(recipe_id), safe="")
        return await self._api_request("POST", f"{SMART_SHOPPING_LIST_BASE}/{seg_list}/recipe/{seg_recipe}?api-version={API_V3}", json=rows)

    async def remove_recipe_from_smart_list(self, list_id: str | int, recipe_id: str | int) -> Any:
        return await self._api_request("DELETE", f"{SMART_SHOPPING_LIST_BASE}/{list_id}/recipe/{recipe_id}?api-version={API_V3}")

    # --- Regular Shopping List (API v2) ---

    async def add_recipe_to_shopping_list(
        self,
        shopping_list_id: str | int,
        recipe_id: str | int,
        ingredients: list[dict[str, Any]] | dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Add a recipe to a regular shopping list (API v2).

        Posts ingredient rows to
        ``/digital/shoppinglist/{list_id}/recipe/{recipe_id}``. When
        ``ingredients`` is omitted the public recipe detail is fetched and
        expanded into the ProductRequest rows the shopping-list API expects
        (internal recipe id, external ingredient/product id, quantity, unit,
        placement, ecological flag). Pass rows explicitly to add a subset or
        override values.

        Returns a dict with the upstream ``result``, the external/internal
        recipe ids and the number of rows posted.
        """
        if ingredients is None:
            recipe = await self.get_recipe_by_id(recipe_id)
            rows = recipe.to_shopping_list_rows()
            internal_recipe_id: int | str | None = recipe.id
        elif isinstance(ingredients, dict):
            rows = [ingredients]
            internal_recipe_id = None
        elif isinstance(ingredients, (list, tuple)):
            rows = list(ingredients)
            internal_recipe_id = None
        else:
            raise CoopAPIError(f"ingredients must be a list of product rows, got {type(ingredients).__name__}")

        if not rows:
            raise CoopAPIError("ingredients must contain at least one row; omit ingredients to add the full recipe")
        if not all(isinstance(row, dict) for row in rows):
            raise CoopAPIError("ingredients must be a list of objects")

        encoded_list = urllib.parse.quote(str(shopping_list_id), safe="")
        encoded_recipe = urllib.parse.quote(str(recipe_id), safe="")
        result = await self._api_request(
            "POST",
            f"{SHOPPING_LIST_BASE}/{encoded_list}/recipe/{encoded_recipe}?api-version={API_V2}",
            json=rows,
        )
        return {
            "result": result,
            "recipe_id": str(recipe_id),
            "internal_recipe_id": str(internal_recipe_id) if internal_recipe_id is not None else None,
            "ingredient_count": len(rows),
        }

    # --- Personalization search (public) ---

    def _pers_params(self, store_id: str | int | None = None, customer_groups: Any = None, device: str | None = None, quick_search: bool = False, **kw: Any) -> dict[str, Any]:
        p: dict[str, Any] = {"api-version": API_V2}
        # Live API requires `store`, not `storeId` (storeId -> 404), and 404/400s
        # without it; default to the online store 253000. Non-online ledgers
        # (e.g. 182300) legally return 200/count=0 — prices are online-scoped.
        p["store"] = store_id or "253000"
        if customer_groups:
            p["customerGroups"] = ",".join(str(x) for x in customer_groups) if isinstance(customer_groups, (list, tuple)) else customer_groups
        if device:
            p["device"] = device
        if quick_search:
            # Web wire name is `direct` (bundle helper 72791); `quickSearch` is ignored upstream.
            p["direct"] = "true"
        p.update(kw)
        return p

    async def search_products_loop(self, query: str, *, store_id: str | int | None = None, page: int = 0, take: int = 20, quick_search: bool = False, search_service: str | None = None, **kw: Any) -> SearchResultsPage:
        body = {"query": query, "resultsOptions": {"skip": page * take, "take": take, **kw}, "relatedResultsOptions": {"skip": 0, "take": 16}}
        data = await self._api_request_public(
            "POST",
            f"{PERSONALIZATION_BASE}/search/products",
            params=self._pers_params(store_id, quick_search=quick_search, **({"searchService": search_service} if search_service else {})),
            json=body,
        )
        return SearchResultsPage.from_dict(data if isinstance(data, dict) else {})

    async def search_stores_loop(self, query: str, *, take: int = 4) -> SearchResultsPage:
        body = {"session": {}, "user": {"active_consent_accepted": True}, "query": query, "resultsOptions": {"skip": 0, "take": take}}
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/stores?api-version={API_V2}", json=body)
        return SearchResultsPage.from_dict(data if isinstance(data, dict) else {})

    async def search_entities(self, query: str, *, store_id: str | int | None = None, take: int = 20, page: int = 0, **kw: Any) -> SearchResultsPage:
        # Without `store` param upstream returns 404 (verified live).
        body = {"query": query, "resultsOptions": {"skip": page * take, "take": take, **kw}}
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/entities", params=self._pers_params(store_id), json=body)
        return SearchResultsPage.from_dict(data if isinstance(data, dict) else {})

    async def search_entities_by_attribute(self, body: dict[str, Any], *, store_id: str | int | None = None) -> SearchResultsPage:
        """Search entities by attribute.

        Live-probed 2026-12-28: upstream requires ``attribute`` as an
        object — flat {"attribute": "brand", "values": [...]} fails with
        400 "Failed to read HTTP message" and {"attributeName": ...}
        with "'attribute' must not be null". Even the object envelope
        answers 200 {} (no results) for every attribute/value tried, so
        the endpoint currently returns nothing upstream. Reasonable flat
        caller formats are normalized into the object envelope here.
        """
        send_body: dict[str, Any] = dict(body) if isinstance(body, dict) else {}
        attr = send_body.get("attribute")
        if isinstance(attr, str):
            values = send_body.pop("values", None)
            if values is None:
                values = send_body.pop("attributeValues", None)
            send_body["attribute"] = {"attributeName": attr, "values": values or []}
        elif attr is None and ("attributeName" in send_body or "values" in send_body):
            send_body["attribute"] = {
                "attributeName": send_body.pop("attributeName", None),
                "values": send_body.pop("values", []),
            }
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/entities/by-attribute", params=self._pers_params(store_id), json=send_body)
        return SearchResultsPage.from_dict(data if isinstance(data, dict) else {})

    async def search_entities_by_id(self, ids: list[str | int], *, store_id: str | int | None = None, customer_groups: Any = None, device: str | None = None) -> list[SearchEntity]:
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/entities/by-id", params=self._pers_params(store_id, customer_groups, device), json=list(ids))
        r = data.get("results") if isinstance(data, dict) else None
        items = (r or {}).get("items") or [] if isinstance(r, dict) else []
        return [SearchEntity.from_dict(x) for x in items if isinstance(x, dict)]

    async def search_pointshop_by_id(self, ids: list[str | int], *, store_id: str | int | None = None) -> list[SearchEntity]:
        # Without api-version/store params upstream 404s (live-verified
        # 2026-12-28: same call with ?api-version=v2&store=253000 -> 200).
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/pointshops/by-id", params=self._pers_params(store_id), json=list(ids))
        items = ((data.get("results") or {}).get("items") or []) if isinstance(data, dict) else []
        return [SearchEntity.from_dict(x) for x in items if isinstance(x, dict) and x.get("type") in ("PartneroffersEntity", "PointshopEntity")]

    async def search_pointshop(self, query: str = "", *, take: int = 20, page: int = 0) -> SearchResultsPage:
        body = {"query": query, "resultsOptions": {"skip": page * take, "take": take}}
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/pointshop?api-version={API_V2}&channel=Coopse", json=body)
        return SearchResultsPage.from_dict(data if isinstance(data, dict) else {})

    async def autocomplete(self, query: str, *, take: int = 5) -> AutocompleteResult:
        body = {"session": {}, "user": {"active_consent_accepted": True}, "query": query, "resultsOptions": {"skip": 0, "take": take}}
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/auto-complete?api-version={API_V2}", json=body)
        return AutocompleteResult.from_dict(data if isinstance(data, dict) else {})

    async def get_related_products(self, product_id: str | int, *, take: int = 10, store_id: str | int | None = None) -> RecommendationResult:
        body = {"entity": {"id": str(product_id), "type": "Product"}, "resultsOptions": {"skip": 0, "take": take}}
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/entities/related", params=self._pers_params(store_id), json=body)
        return RecommendationResult.from_dict(data if isinstance(data, dict) else {})

    async def get_related_products_multiple(self, product_ids: list[str | int], *, take: int = 10, store_id: str | int | None = None) -> RecommendationResult:
        body = [{"entity": {"id": str(i), "type": "Product"}, "resultsOptions": {"skip": 0, "take": take}} for i in product_ids]
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/products/multiple/related", params=self._pers_params(store_id), json=body)
        # Live shape: [{productId: {count, items}}] — a list keyed by product id.
        items: list[dict[str, Any]] = []
        if isinstance(data, list):
            for el in data:
                if isinstance(el, dict):
                    for inner in el.values():
                        if isinstance(inner, dict):
                            items.extend(x for x in inner.get("items") or [] if isinstance(x, dict))
        elif isinstance(data, dict):
            r = data.get("results") if isinstance(data.get("results"), dict) else data
            items = [x for x in r.get("items") or [] if isinstance(x, dict)] if isinstance(r, dict) else []
        raw: dict[str, Any] = data if isinstance(data, dict) else ({"results": data} if isinstance(data, list) else {})
        return RecommendationResult(items=[SearchEntity.from_dict(x) for x in items], raw=raw)

    async def get_product_promotions(self, body: dict[str, Any], *, store_id: str | int | None = None) -> SearchResultsPage:
        """Product promotions, optionally filtered to requested EANs.

        Live-verified 2026-12-28: upstream ignores the request body
        entirely (every body shape returns the same unfiltered promotion
        list). When the caller asks for specific products (``eans`` /
        ``ids`` / ``entity.id`` in the body), filter the returned items
        client-side over a wider first page so the result actually
        corresponds to the request.
        """
        requested: set[str] = set()
        if isinstance(body, dict):
            for key in ("eans", "ids", "productIds"):
                vals = body.get(key)
                if isinstance(vals, (list, tuple, set)):
                    requested.update(str(v) for v in vals if v is not None)
                elif vals is not None:
                    requested.add(str(vals))
            entity = body.get("entity")
            if isinstance(entity, dict) and entity.get("id") is not None:
                requested.add(str(entity["id"]))
            products = body.get("products")
            if isinstance(products, list):
                for p in products:
                    if isinstance(p, dict):
                        for k in ("ean", "id", "externalId"):
                            if p.get(k) is not None:
                                requested.add(str(p[k]))
        send_body: dict[str, Any] = dict(body) if isinstance(body, dict) else {}
        opts = send_body.get("resultsOptions") if isinstance(send_body.get("resultsOptions"), dict) else {}
        opts = {**opts}
        if requested and "take" not in opts:
            opts["take"] = 100
        opts.setdefault("skip", 0)
        send_body["resultsOptions"] = opts
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/products/promotions", params=self._pers_params(store_id), json=send_body)
        page = SearchResultsPage.from_dict(data if isinstance(data, dict) else {})
        if requested:
            page.items = [it for it in page.items if it.id in requested or str((it.raw or {}).get("ean") or "") in requested]
            page.count = len(page.items)
        return page

    async def get_popular_recommendations(self, *, store_id: str | int | None = None, take: int = 20, **kw: Any) -> RecommendationResult:
        body = {"entityType": ["Product"], **kw, "resultsOptions": {"skip": 0, "take": take}}
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/recommend/popular", params=self._pers_params(store_id), json=body)
        return RecommendationResult.from_dict(data if isinstance(data, dict) else {})

    async def get_basket_recommendations(self, body: dict[str, Any], *, store_id: str | int | None = None) -> RecommendationResult:
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/recommend/basket", params=self._pers_params(store_id), json=body)
        return RecommendationResult.from_dict(data if isinstance(data, dict) else {})

    async def get_complementary_recommendations(self, body: dict[str, Any], *, store_id: str | int | None = None, customer_groups: Any = None, device: str | None = None) -> RecommendationResult:
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/recommend/complementary", params=self._pers_params(store_id, customer_groups, device), json=body)
        return RecommendationResult.from_dict(data if isinstance(data, dict) else {})

    async def get_recent_recommendations(self, *, behavior_type: str | None = None, page: int = 0, take: int = 20, store_id: str | int | None = None, **kw: Any) -> RecommendationResult:
        body: dict[str, Any] = {"entityType": ["Product"], "forUserId": "(CurrentUser)", "resultsOptions": {"skip": page * take, "take": take, **kw}}
        if behavior_type:
            body["behaviorType"] = behavior_type
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/recommend/recent", params=self._pers_params(store_id, quick_search=True), json=body)
        return RecommendationResult.from_dict(data if isinstance(data, dict) else {})

    async def get_recent_recipe_recommendations(self, *, take: int = 20, page: int = 0, behavior_type: str | None = None) -> RecommendationResult:
        # Without api-version param upstream returns 404 (verified live).
        body: dict[str, Any] = {"behaviorType": behavior_type, "resultsOptions": {"skip": page * take, "take": take}}
        data = await self._api_request_public("POST", f"{PERSONALIZATION_BASE}/search/recommend/recipes/recent", params={"api-version": API_V2}, json=body)
        return RecommendationResult.from_dict(data if isinstance(data, dict) else {})

    # --- Article sustainability (public) ---

    async def get_article_sustainability(self, article_id: str | int) -> ArticleSustainability:
        data = await self._api_request_public("GET", f"{ARTICLE_BASE}/search/articles/sustainability/{article_id}?api-version={API_V1}")
        return ArticleSustainability.from_dict(data if isinstance(data, dict) else {}, str(article_id))

    # --- Recipe extras ---

    async def get_recipe_rating(self, recipe_id: str | int) -> RecipeRating:
        """Public recipe rating.

        The dedicated /rating route 404s upstream (live-verified
        2026-12-28, incl. /ratings variant); the same average rating and
        vote count are served on the recipe detail payload, so fall back
        to that instead of surfacing a dead route as an error.
        """
        try:
            data = await self._api_request_public("GET", f"{RECIPE_DETAIL_BASE}/recipes/{recipe_id}/rating?api-version={API_V1}")
            return RecipeRating.from_dict(data if isinstance(data, dict) else {})
        except CoopNotFoundError:
            detail = await self.get_recipe_by_id(recipe_id)
            raw = detail.raw if isinstance(detail.raw, dict) else {}
            rating = raw.get("avgRating", raw.get("averageRating"))
            return RecipeRating(rating=rating, raw={"rating": rating, "averageRating": rating, "numberOfVotes": raw.get("numberOfVotes")})

    async def get_my_recipe_rating(self, recipe_id: str | int) -> RecipeRating:
        """Own rating; "not rated yet" (upstream 404) is a legitimate
        empty answer, not an error."""
        try:
            data = await self._api_request("GET", f"{RECIPE_DETAIL_BASE}/recipes/{recipe_id}/rating/me?api-version={API_V1}")
            return RecipeRating.from_dict(data if isinstance(data, dict) else {})
        except CoopAPIError as e:
            if e.status_code == 404 or isinstance(e, CoopNotFoundError):
                return RecipeRating(rating=None, raw={"rating": None, "exists": False})
            raise

    async def rate_recipe(self, recipe_id: str | int, rating: int) -> Any:
        return await self._api_request("POST", f"{RECIPE_DETAIL_BASE}/recipes/{recipe_id}/rating?api-version={API_V1}", json={"rating": rating})

    async def get_recipe_comments(self, recipe_id: str | int) -> list[RecipeComment]:
        data = await self._api_request_public("GET", f"{RECIPE_DETAIL_BASE}/recipes/{recipe_id}/comments?api-version={API_V1}")
        rows = data if isinstance(data, list) else (data.get("comments") or []) if isinstance(data, dict) else []
        return [RecipeComment.from_dict(x) for x in rows if isinstance(x, dict)]

    async def save_recipe_comment(self, recipe_external_id: str | int, author_name: str, comment: str) -> Any:
        return await self._api_request("POST", f"{RECIPE_DETAIL_BASE}/recipes/{recipe_external_id}/comment?api-version={API_V1}", json={"name": author_name, "comment": comment})

    async def get_favorite_recipes(self) -> list[RecipeDetail]:
        data = await self._api_request("GET", f"{RECIPE_DETAIL_BASE}/favorites/me?api-version={API_V1}")
        rows = data if isinstance(data, list) else (data.get("recipes") or data.get("items") or []) if isinstance(data, dict) else []
        return [RecipeDetail.from_dict(x) for x in rows if isinstance(x, dict)]

    async def save_favorite_recipe(self, recipe_id: str | int) -> bool:
        data = await self._api_request("POST", f"{RECIPE_DETAIL_BASE}/recipes/{recipe_id}/favorite?api-version={API_V1}")
        return bool(data.get("addFavoriteRecipeResult") or data.get("addFavoriteRecipeResul")) if isinstance(data, dict) else False

    async def remove_favorite_recipe(self, recipe_id: str | int) -> bool:
        data = await self._api_request("DELETE", f"{RECIPE_DETAIL_BASE}/recipes/{recipe_id}/favorite?api-version={API_V1}")
        return bool(data.get("removeFavoriteRecipeResult") or data.get("removeFavoriteRecipeResul")) if isinstance(data, dict) else False

    async def get_recipe_categories(self) -> Any:
        return await self._api_request_public("GET", f"{RECIPE_DETAIL_BASE}/categories?api-version={API_V1}")

    async def get_recipe_categories_by_id(self, recipe_id: str | int) -> Any:
        return await self._api_request_public("GET", f"{RECIPE_DETAIL_BASE}/recipes/{recipe_id}/categories?api-version={API_V1}")

    # NOTE: the hybris cart substitutes route
    # (GET /api/hybris/carts/current/recipe/{substituteId}) is intentionally
    # not exposed: it resolves substitutes for items in the web shop's
    # server-side cart only (the id is a cart-item substituteIdentifier no
    # read endpoint returns), so it cannot work stand-alone. Removed
    # 2026-12-28 per Coop (hybris cart-bound), see MCP/HA tool removal.

    async def search_recipes_by_ean(self, eans: Any) -> Any:
        """Search recipes by EAN. Upstream expects a JSON object
        {"eans": [...]} — a bare array is rejected (400). Callers may
        pass a list/tuple/set of EANs, a single EAN, or the object."""
        if isinstance(eans, (list, tuple, set)):
            payload: Any = {"eans": [str(e) for e in eans]}
        elif isinstance(eans, dict):
            payload = eans
        elif eans is None:
            payload = {"eans": []}
        else:
            payload = {"eans": [str(eans)]}
        return await self._api_request("POST", f"{RECIPE_DETAIL_BASE}/northfork/search/ean?api-version={API_V1}", json=payload)

    async def clear_rating_cache(self, page_url: str, recipe_id: str | int, rating: int) -> Any:
        """Clear www-origin recipe rating cache (PUT /api/userprofile/clearratingcache/)."""
        data = await self._api_request("PUT", "https://www.coop.se/api/userprofile/clearratingcache/", json={"recipeId": recipe_id, "rating": rating, "url": page_url})
        return data

    async def clear_favorite_stores_cache(self) -> Any:
        return await self._api_request("PUT", "https://www.coop.se/api/userprofile/store/clearuserfavoritestorescache")

    async def get_purchase_history(self, year: int | None = None, month: int | None = None) -> PurchaseHistory:
        """Fetch monthly purchase and points history."""
        now = datetime.now(timezone.utc)
        target_year = year or now.year
        target_month = month or now.month

        url = f"{API_BASE}/account/points/purchasehistory/{target_year}/{target_month:02d}?api-version={API_V3}"
        data = await self._api_request("GET", url)
        return PurchaseHistory.from_list(data if isinstance(data, list) else [], target_year, target_month)
