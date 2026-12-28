"""Tests for CoopAsyncClient async client."""

import asyncio
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest

from coop_api import CoopAPIError, CoopAsyncClient, CoopAuthError, CoopConnectionError, CoopNotFoundError
from coop_api.config import (
    DEFAULT_SUB_KEY,
)


def make_mock_response(status=200, json_data=None, text_data=""):
    """Create a mock response that works as async context manager."""
    mock = AsyncMock()
    mock.__aenter__ = AsyncMock(return_value=mock)
    mock.__aexit__ = AsyncMock(return_value=None)
    mock.status = status
    mock.headers = {"Content-Type": "application/json"}
    mock.json = AsyncMock(return_value=json_data or {})
    mock.text = AsyncMock(return_value=text_data)
    return mock


def make_mock_session_method(mock_response):
    """Create a mock for session.get or session.request (sync methods returning async CM)."""
    mock = MagicMock()
    mock.return_value = mock_response
    return mock


class TestCoopAsyncClientPublicEndpoints:
    """Tests for public endpoints that don't require session cookie."""

    @pytest.fixture
    def client(self, mock_session):
        """Create a client without session cookie for public endpoints."""
        return CoopAsyncClient(
            session=mock_session,
            session_cookie="",  # Empty cookie for public APIs
            subscription_key=DEFAULT_SUB_KEY,
        )

    @pytest.mark.asyncio
    async def test_search_recipes_without_cookie(self, client, mock_session):
        """Recipe search should work without session cookie."""
        mock_response = make_mock_response(json_data={"results": {"count": 1, "items": [{"id": 123, "title": "Test Recipe", "categories": ["Middag"]}], "facets": [{"values": [{"name": "Middag"}]}]}})
        mock_session.request = make_mock_session_method(mock_response)

        result = await client.search_recipes(query="pasta")

        assert result is not None
        mock_session.request.assert_called_once()
        # Verify headers
        call_kwargs = mock_session.request.call_args[1]
        assert "Ocp-Apim-Subscription-Key" in call_kwargs.get("headers", {})
        assert "Authorization" not in call_kwargs.get("headers", {})

    @pytest.mark.asyncio
    async def test_get_recipe_by_id_without_cookie(self, client, mock_session):
        """Recipe detail should work without session cookie."""
        mock_response = make_mock_response(
            json_data={
                "id": 123,
                "title": "Test Recipe",
                "ingredients": [],
                "cookingInstructions": [],
            }
        )
        mock_session.request = make_mock_session_method(mock_response)

        result = await client.get_recipe_by_id(123)

        assert result is not None
        mock_session.request.assert_called_once()
        call_kwargs = mock_session.request.call_args[1]
        assert "Ocp-Apim-Subscription-Key" in call_kwargs.get("headers", {})
        assert "Authorization" not in call_kwargs.get("headers", {})

    @pytest.mark.asyncio
    async def test_get_stores_by_coordinates_without_cookie(self, client, mock_session):
        """Store lookup by coordinates should work without session cookie."""
        mock_response = make_mock_response(json_data={"stores": [{"storeId": "123", "name": "Test Store"}]})
        mock_session.request = make_mock_session_method(mock_response)

        result = await client.get_stores_by_coordinates(59.3293, 18.0686)

        assert isinstance(result, list)
        mock_session.request.assert_called_once()
        call_kwargs = mock_session.request.call_args[1]
        assert "Ocp-Apim-Subscription-Key" in call_kwargs.get("headers", {})
        assert "Authorization" not in call_kwargs.get("headers", {})

    @pytest.mark.asyncio
    async def test_search_products_loop_without_cookie(self, client, mock_session):
        mock_response = make_mock_response(json_data={"results": {"count": 1, "items": [{"id": "1", "type": "Product", "title": "Mjölk"}]}})
        mock_session.request = make_mock_session_method(mock_response)
        result = await client.search_products_loop("mjölk", store_id="253000")
        assert result.count == 1 and result.items[0].title == "Mjölk"
        call_kwargs = mock_session.request.call_args[1]
        assert "Authorization" not in call_kwargs.get("headers", {})

    @pytest.mark.asyncio
    async def test_autocomplete_without_cookie(self, client, mock_session):
        mock_response = make_mock_response(json_data={"queries": ["mjölk"], "scopedQuery": "mj"})
        mock_session.request = make_mock_session_method(mock_response)
        result = await client.autocomplete("mj")
        assert result.queries == ["mjölk"]

    @pytest.mark.asyncio
    async def test_get_stores_by_ids_without_cookie(self, client, mock_session):
        mock_response = make_mock_response(json_data={"stores": [{"storeId": "253000", "name": "Coop"}]})
        mock_session.request = make_mock_session_method(mock_response)
        result = await client.get_stores_by_ids(["253000"])
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_get_article_sustainability_without_cookie(self, client, mock_session):
        mock_response = make_mock_response(json_data={"foo": "bar"})
        mock_session.request = make_mock_session_method(mock_response)
        result = await client.get_article_sustainability("123")
        assert result.article_id == "123" and result.raw == {"foo": "bar"}

    @pytest.mark.asyncio
    async def test_get_recipe_comments_without_cookie(self, client, mock_session):
        mock_response = make_mock_response(json_data=[{"comment": "Nice"}])
        mock_session.request = make_mock_session_method(mock_response)
        result = await client.get_recipe_comments(42)
        assert len(result) == 1

    @pytest.mark.asyncio
    async def test_get_store_info_without_cookie(self, client, mock_session):
        """Store info should work without session cookie."""
        mock_response = make_mock_response(
            json_data={
                "storeId": "123",
                "name": "Test Store",
            }
        )
        mock_session.request = make_mock_session_method(mock_response)

        result = await client.get_store_info("123")

        assert result is not None
        mock_session.request.assert_called_once()
        call_kwargs = mock_session.request.call_args[1]
        assert "Ocp-Apim-Subscription-Key" in call_kwargs.get("headers", {})
        assert "Authorization" not in call_kwargs.get("headers", {})


class TestCoopAsyncClientAuthenticatedEndpoints:
    """Tests for endpoints that require session cookie."""

    @pytest.fixture
    def client(self, mock_session):
        """Create a client with session cookie for authenticated endpoints."""
        return CoopAsyncClient(
            session=mock_session,
            session_cookie="test-session-cookie",
            subscription_key=DEFAULT_SUB_KEY,
        )

    @pytest.mark.asyncio
    async def test_token_refresh_requires_cookie(self, client):
        """Token refresh should fail without session cookie."""
        client._session_cookie = ""
        client._access_token = None

        with pytest.raises(CoopAuthError, match="Session cookie required"):
            await client._async_refresh_token()

    @pytest.mark.asyncio
    async def test_token_refresh_invalid_cookie(self, client, mock_session):
        """Token refresh should raise CoopAuthError on 401."""
        mock_response = make_mock_response(status=401, text_data="Unauthorized")
        mock_session.get = make_mock_session_method(mock_response)

        client._access_token = None

        with pytest.raises(CoopAuthError, match="Invalid session cookie"):
            await client._async_refresh_token()

    @pytest.mark.asyncio
    async def test_token_refresh_success(self, client, mock_session):
        """Token refresh should work with valid cookie."""
        mock_response = make_mock_response(
            json_data={
                "token": "test-access-token",
                "expires_in": 3600,
            }
        )
        mock_session.get = make_mock_session_method(mock_response)

        client._access_token = None

        await client._async_refresh_token()

        assert client._access_token == "test-access-token"
        assert client._token_expires > datetime.now(UTC)

    @pytest.mark.asyncio
    async def test_concurrent_token_refresh_uses_lock(self, client, mock_session):
        """Concurrent token refreshes should be serialized via lock."""
        call_count = 0

        def make_response(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            return make_mock_response(json_data={"token": f"token-{call_count}", "expires_in": 3600})

        # session.get is a sync method returning async CM, so we use MagicMock
        mock_session.get = MagicMock(side_effect=make_response)
        client._access_token = None

        # Fire multiple concurrent requests
        tasks = [client._async_refresh_token() for _ in range(5)]
        await asyncio.gather(*tasks)

        # Should only have called token endpoint once due to lock
        assert call_count == 1


class TestCoopAsyncClientErrorHandling:
    """Tests for error handling in public endpoints."""

    @pytest.fixture
    def client(self, mock_session):
        client = CoopAsyncClient(
            session=mock_session,
            session_cookie="test-cookie",
            subscription_key=DEFAULT_SUB_KEY,
        )
        return client

    @pytest.mark.asyncio
    async def test_public_401_raises_auth_error(self, client, mock_session):
        """401 response in public endpoint should raise CoopAuthError."""
        mock_response = make_mock_response(status=401, text_data="Unauthorized")
        mock_session.request = make_mock_session_method(mock_response)

        with pytest.raises(CoopAuthError):
            await client._api_request_public("GET", "https://api.test/endpoint")

    @pytest.mark.asyncio
    async def test_public_404_raises_not_found(self, client, mock_session):
        """404 response in public endpoint should raise CoopNotFoundError."""
        mock_response = make_mock_response(status=404, text_data="Not Found")
        mock_session.request = make_mock_session_method(mock_response)

        with pytest.raises(CoopNotFoundError):
            await client._api_request_public("GET", "https://api.test/endpoint")

    @pytest.mark.asyncio
    async def test_public_500_raises_api_error(self, client, mock_session):
        """500 response in public endpoint should raise CoopAPIError."""
        mock_response = make_mock_response(status=500, text_data="Internal Server Error")
        mock_session.request = make_mock_session_method(mock_response)

        with pytest.raises(CoopAPIError, match="API error 500"):
            await client._api_request_public("GET", "https://api.test/endpoint")

    @pytest.mark.asyncio
    async def test_public_connection_error_wrapped(self, client, mock_session):
        """Connection errors in public endpoint should be wrapped in CoopConnectionError."""
        mock_session.request = MagicMock(side_effect=aiohttp.ClientError("Connection failed"))

        with pytest.raises(CoopConnectionError):
            await client._api_request_public("GET", "https://api.test/endpoint")


class TestSubscriptionKeySelection:
    """Tests for correct subscription key selection per API domain."""

    @pytest.fixture
    def client(self, mock_session):
        return CoopAsyncClient(
            session=mock_session,
            session_cookie="test-cookie",
            subscription_key="custom-sub-key",
        )

    def test_shopping_list_uses_receipt_sub_key(self, client):
        url = "https://proxy.api.coop.se/digital/shoppinglist/test"
        assert client._get_sub_key_for_url(url) == "1859ada0cc7f4a60b6b9a60a60adc75d"

    def test_store_uses_store_sub_key(self, client):
        url = "https://proxy.api.coop.se/external/store/stores/123"
        assert client._get_sub_key_for_url(url) == "990520e65cc44eef89e9e9045b57f4e9"

    def test_recipe_search_uses_default_key(self, client):
        url = "https://external.api.coop.se/personalization/search/recipes"
        assert client._get_sub_key_for_url(url) == DEFAULT_SUB_KEY

    def test_recipe_detail_uses_default_key(self, client):
        url = "https://proxy.api.coop.se/external/recipe/recipes/123"
        assert client._get_sub_key_for_url(url) == DEFAULT_SUB_KEY

    def test_personal_offers_uses_default_key(self, client):
        url = "https://external.api.coop.se/digital/personaloffers/offers"
        assert client._get_sub_key_for_url(url) == DEFAULT_SUB_KEY

    def test_offers_uses_default_key(self, client):
        url = "https://external.api.coop.se/dke/offers/sorting-groups/123"
        assert client._get_sub_key_for_url(url) == DEFAULT_SUB_KEY

    def test_loyalty_uses_default_key(self, client):
        url = "https://external.api.coop.se/loyalty/account/points"
        assert client._get_sub_key_for_url(url) == DEFAULT_SUB_KEY

    def test_custom_sub_key_used_for_unknown_domain(self, client):
        url = "https://unknown.api.coop.se/something"
        assert client._get_sub_key_for_url(url) == "custom-sub-key"


class TestOfferProductBuilding:
    """Offer -> REST POST /{listId}/offer/{offerType}:{offerId} (no body)."""

    @pytest.fixture
    def client(self, mock_session):
        c = CoopAsyncClient(
            session=mock_session,
            session_cookie="test-cookie",
            subscription_key=DEFAULT_SUB_KEY,
        )
        c._access_token = "test-access-token"
        c._token_expires = datetime.max.replace(tzinfo=UTC)
        return c

    @pytest.mark.asyncio
    async def test_personal_offer_uses_adobe_numeric_id(self, client, mock_session):
        # Live-verified 2026-12-28: app-created rows are
        # offerType=ADOBE with offerIdentifier = numeric offer.id; the hex
        # activation identifier as GKE produces rows the app ignores.
        from coop_api import PersonalOffer

        mock_session.request = make_mock_session_method(make_mock_response(json_data={}))
        offer = PersonalOffer.from_dict(
            {
                "id": 9029438,
                "identifier": "01a2584fbd2267fe5855f55a8d2c992e",
                "status": 1,
                "offer": {"id": 9029438, "name": "Billigare mjölk"},
            }
        )
        await client.add_offer_to_shopping_list("3114703", offer)
        args, kwargs = mock_session.request.call_args
        url = args[1] if len(args) > 1 else kwargs["url"]
        assert "/3114703/offer/ADOBE:9029438" in url
        assert "api-version=v3" in url
        assert "json" not in kwargs

    @pytest.mark.asyncio
    async def test_store_deal_uses_dke_and_campaign_id(self, client, mock_session):
        from coop_api import Deal

        mock_session.request = make_mock_session_method(make_mock_response(json_data={}))
        deal = Deal.from_dict(
            {
                "id": "1452-47032-1136639",
                "campaignId": "1452-47032-1136639",
                "heading": "Arla Mjölk 1L",
                "content": {"title": "Arla Mjölk 1L", "brand": "Arla"},
            }
        )
        await client.add_deal_to_shopping_list("3114703", deal)
        args, kwargs = mock_session.request.call_args
        url = args[1] if len(args) > 1 else kwargs["url"]
        assert "/3114703/offer/DKE:1452-47032-1136639" in url
        assert "api-version=v3" in url
        assert "json" not in kwargs

    @pytest.mark.asyncio
    async def test_remove_offer_uses_delete(self, client, mock_session):
        mock_session.request = make_mock_session_method(make_mock_response(json_data={}))
        await client.remove_offer_from_shopping_list("3114703", "1452-47032-1136639")
        args, kwargs = mock_session.request.call_args
        assert args[0] == "DELETE"
        url = args[1] if len(args) > 1 else kwargs["url"]
        assert "/3114703/offer/1452-47032-1136639" in url


class TestVerifiedBugFixes:
    """Live-probe-verified (Dec 2026) endpoint/param fixes."""

    @pytest.fixture
    def client(self, mock_session):
        c = CoopAsyncClient(session=mock_session, session_cookie="test-cookie", subscription_key=DEFAULT_SUB_KEY)
        c._access_token = "test-access-token"
        c._token_expires = datetime.max.replace(tzinfo=UTC)
        return c

    @pytest.mark.asyncio
    async def test_activate_offer_uses_put(self, client, mock_session):
        mock_session.request = make_mock_session_method(make_mock_response(json_data={"offerActivated": True}))
        await client.activate_offer("01a2584fbd2267fe5855f55a8d2c992e")
        args, kwargs = mock_session.request.call_args
        assert args[0] == "PUT"
        url = args[1] if len(args) > 1 else kwargs["url"]
        assert "/offers/activate/01a2584fbd2267fe5855f55a8d2c992e" in url
        assert "api-version=v2" in url and "channels=Coopse" in url

    @pytest.mark.asyncio
    async def test_search_entities_sends_store_param(self, client, mock_session):
        mock_session.request = make_mock_session_method(make_mock_response(json_data={"results": {"count": 0, "items": []}}))
        await client.search_entities("mjölk", store_id="253000")
        args, kwargs = mock_session.request.call_args
        url = args[1] if len(args) > 1 else kwargs["url"]
        params = kwargs.get("params") or {}
        assert params.get("store") == "253000" or "store=253000" in url

    @pytest.mark.asyncio
    async def test_recent_recipe_recommendations_sends_api_version(self, client, mock_session):
        mock_session.request = make_mock_session_method(make_mock_response(json_data={"results": {"count": 0, "items": []}}))
        await client.get_recent_recipe_recommendations()
        args, kwargs = mock_session.request.call_args
        url = args[1] if len(args) > 1 else kwargs["url"]
        params = kwargs.get("params") or {}
        assert params.get("api-version") == "v2" or "api-version=v2" in url

    def test_pers_params_uses_direct_not_quicksearch(self, client):
        p = client._pers_params("253000", quick_search=True)
        assert p.get("direct") == "true"
        assert "quickSearch" not in p

    @pytest.mark.asyncio
    async def test_related_multiple_parses_keyed_list(self, client, mock_session):
        """Live: upstream returns [{productId: {count, items}}], not a dict."""
        payload = [{"7350090451422": {"count": 2, "items": [{"id": "1", "type": "Product", "name": "Rel A"}, {"id": "2", "type": "Product", "name": "Rel B"}]}}]
        mock_session.request = make_mock_session_method(make_mock_response(json_data=payload))
        result = await client.get_related_products_multiple(["7350090451422"], store_id="253000")
        assert [i.id for i in result.items] == ["1", "2"]

    @pytest.mark.asyncio
    async def test_related_sends_default_online_store(self, client, mock_session):
        """Live: without store param, entities/related 404s."""
        mock_session.request = make_mock_session_method(make_mock_response(json_data={"results": {"count": 0, "items": []}}))
        await client.get_related_products("7350090451422")
        args, kwargs = mock_session.request.call_args
        url = args[1] if len(args) > 1 else kwargs["url"]
        params = kwargs.get("params") or {}
        assert params.get("store") == "253000" or "store=253000" in url

    @pytest.mark.asyncio
    async def test_popular_sends_store(self, client, mock_session):
        """Live: recommend/popular 400s without store."""
        mock_session.request = make_mock_session_method(make_mock_response(json_data={"results": {"count": 0, "items": []}}))
        await client.get_popular_recommendations()
        args, kwargs = mock_session.request.call_args
        url = args[1] if len(args) > 1 else kwargs["url"]
        params = kwargs.get("params") or {}
        assert params.get("store") == "253000" or "store=253000" in url

    @pytest.mark.asyncio
    async def test_recent_sends_store(self, client, mock_session):
        """Live: recommend/recent 400s without store."""
        mock_session.request = make_mock_session_method(make_mock_response(json_data={"results": {"count": 0, "items": []}}))
        await client.get_recent_recommendations()
        args, kwargs = mock_session.request.call_args
        url = args[1] if len(args) > 1 else kwargs["url"]
        params = kwargs.get("params") or {}
        assert params.get("store") == "253000" or "store=253000" in url

    @pytest.mark.asyncio
    async def test_stores_by_ids_uses_ledger_param_for_6digit(self, client, mock_session):
        """Live: storeIds expects internal id (517), ledgerAccountNumbers the 6-digit ledger (182300)."""
        mock_session.request = make_mock_session_method(make_mock_response(json_data=[{"storeId": 517, "ledgerAccountNumber": "182300"}]))
        await client.get_stores_by_ids(["182300"])
        args, kwargs = mock_session.request.call_args
        url = args[1] if len(args) > 1 else kwargs["url"]
        assert "ledgerAccountNumbers=182300" in url

    @pytest.mark.asyncio
    async def test_stores_by_ids_keeps_storeids_param_for_internal(self, client, mock_session):
        mock_session.request = make_mock_session_method(make_mock_response(json_data=[{"storeId": 517}]))
        await client.get_stores_by_ids([517])
        args, kwargs = mock_session.request.call_args
        url = args[1] if len(args) > 1 else kwargs["url"]
        assert "storeIds=517" in url

    @pytest.mark.asyncio
    async def test_public_request_sets_browser_ua(self, client, mock_session):
        mock_session.request = make_mock_session_method(make_mock_response(json_data={}))
        await client.search_products_loop("mjölk", store_id="253000")
        _, kwargs = mock_session.request.call_args
        ua = kwargs.get("headers", {}).get("User-Agent", "")
        assert ua.startswith("Mozilla/5.0")

    @pytest.mark.asyncio
    async def test_proxy_request_keeps_ios_ua(self, client, mock_session):
        mock_session.request = make_mock_session_method(make_mock_response(json_data={"stores": []}))
        await client.get_stores_by_coordinates(59.3293, 18.0686)
        _, kwargs = mock_session.request.call_args
        assert kwargs.get("headers", {}).get("User-Agent") == "coopapp-ios-7.34"

    @pytest.mark.asyncio
    async def test_current_user_uses_www_route(self, client, mock_session):
        """Live-verified: www /api/userprofile/currentuser authenticates by
        session cookie only — a Bearer token gets 204 even when valid.
        The client must send Cookie and no Authorization header."""
        mock_session.get = make_mock_session_method(make_mock_response(json_data={"email": "a@b.se", "firstName": "A", "id": "1", "lastName": "B", "medmeraId": "9"}))
        user = await client.get_current_user()
        assert user.to_dict()["email"] == "a@b.se"  # CurrentUser is a raw passthrough
        args, kwargs = mock_session.get.call_args
        url = args[0] if args else kwargs["url"]
        assert url == "https://www.coop.se/api/userprofile/currentuser"
        headers = kwargs.get("headers", {})
        assert headers.get("Cookie", "").startswith(".AspNetCore.Cookies=")
        assert "Authorization" not in headers


class TestCoopAsyncClientLifecycle:
    """Tests for client lifecycle management."""

    @pytest.fixture
    def client(self, mock_session):
        return CoopAsyncClient(
            session=mock_session,
            session_cookie="test-cookie",
            subscription_key=DEFAULT_SUB_KEY,
        )

    @pytest.mark.asyncio
    async def test_close_closes_session(self, client, mock_session):
        """close() should close the underlying session."""
        await client.close()
        mock_session.close.assert_called_once()
        assert client._closed is True

    @pytest.mark.asyncio
    async def test_context_manager(self, mock_session):
        """Async context manager should work."""
        client = CoopAsyncClient(
            session=mock_session,
            session_cookie="test-cookie",
        )
        async with client as c:
            assert c is client
        mock_session.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_double_close_safe(self, client, mock_session):
        """Calling close twice should be safe."""
        await client.close()
        await client.close()  # Should not raise
        assert mock_session.close.call_count == 1


class TestAddRecipeToShoppingList:
    """Recipe -> regular shopping list (v2) rows and POST."""

    RECIPE = {
        "id": 12833,
        "externalId": 4628368,
        "recipePart": [
            {
                "id": 285668,
                "recipeId": 12833,
                "ingredients": [
                    {
                        "id": 1671187,
                        "recipePartId": 285668,
                        "name": "pasta",
                        "quantity": "320.0",
                        "unit": "g",
                        "ingredient": {
                            "id": 1865,
                            "singularName": "pasta",
                            "pluralName": "pasta",
                            "externalId": 12079,
                            "placement": "Mos · Pasta · Ris",
                            "hasOrganicAlternative": True,
                        },
                    },
                    {
                        "id": 1671188,
                        "recipePartId": 285668,
                        "name": "rödlök",
                        "quantity": "1.0",
                        "unit": "",
                        "ingredient": {
                            "id": 11939,
                            "singularName": "rödlök",
                            "pluralName": "rödlökar",
                            "externalId": 11939,
                            "placement": "Frukt och grönt",
                            "hasOrganicAlternative": True,
                        },
                    },
                ],
            }
        ],
    }

    @pytest.fixture
    def client(self, mock_session):
        client = CoopAsyncClient(
            session=mock_session,
            session_cookie="test-cookie",
            subscription_key=DEFAULT_SUB_KEY,
        )
        client._access_token = "test-access-token"
        client._token_expires = datetime.max.replace(tzinfo=UTC)
        return client

    @pytest.mark.asyncio
    async def test_expands_recipe_detail_into_rows(self, client, mock_session):
        calls = []

        def fake_request(*args, **kwargs):
            calls.append((args, kwargs))
            url = kwargs.get("url") or (args[1] if len(args) > 1 else "")
            if "/external/recipe/recipes/4628368" in url:
                return make_mock_response(json_data=self.RECIPE)
            return make_mock_response(json_data={})

        mock_session.request = MagicMock(side_effect=fake_request)
        result = await client.add_recipe_to_shopping_list("3134989", 4628368)

        assert result["ingredient_count"] == 2
        assert result["internal_recipe_id"] == "12833"
        assert len(calls) == 2
        post_args, post_kwargs = calls[1]
        assert post_args[0] == "POST"
        assert post_args[1] == "https://proxy.api.coop.se/digital/shoppinglist/3134989/recipe/4628368?api-version=v2"
        rows = post_kwargs["json"]
        assert rows[0] == {
            "recipeId": 12833,
            "externalIngredientID": 12079,
            "id": 0,
            "name": "pasta",
            "quantity": "320.0",
            "unit": "g",
            "placement": "Mos · Pasta · Ris",
            "pluralName": "pasta",
            "availableAsEcological": True,
            "checked": False,
            "ean": None,
        }
        assert rows[1]["unit"] is None
        assert rows[1]["externalIngredientID"] == 11939
        assert rows[1]["name"] == "rödlök"

    @pytest.mark.asyncio
    async def test_explicit_rows_skip_recipe_fetch(self, client, mock_session):
        calls = []

        def fake_request(*args, **kwargs):
            calls.append((args, kwargs))
            return make_mock_response(json_data={})

        mock_session.request = MagicMock(side_effect=fake_request)
        rows = [
            {
                "recipeId": 12833,
                "externalIngredientID": 12079,
                "id": 0,
                "name": "pasta",
                "quantity": "320.0",
                "unit": "g",
                "placement": "Mos",
                "pluralName": "pasta",
                "availableAsEcological": True,
                "checked": False,
                "ean": None,
            }
        ]
        result = await client.add_recipe_to_shopping_list("3134989", 4628368, rows)

        assert len(calls) == 1
        assert calls[0][0][0] == "POST"
        assert result["internal_recipe_id"] is None
        assert result["ingredient_count"] == 1

    @pytest.mark.asyncio
    async def test_empty_rows_rejected(self, client):
        with pytest.raises(CoopAPIError, match="at least one row"):
            await client.add_recipe_to_shopping_list("3134989", 4628368, [])
