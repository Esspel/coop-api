"""Tests for CoopSyncClient sync client."""

from unittest.mock import MagicMock, patch

import httpx
import pytest

from coop_api import CoopAPIError, CoopAuthError, CoopConnectionError, CoopNotFoundError, CoopSyncClient
from coop_api.config import API_V1, DEFAULT_SUB_KEY, RECIPE_DETAIL_BASE


class TestCoopSyncClient:
    """Tests for the synchronous CoopSyncClient."""

    @pytest.fixture
    def client(self):
        """Create a sync client with test API key."""
        return CoopSyncClient(api_key="test-key")

    def test_init_requires_api_key(self):
        """Client should require an API key."""
        with pytest.raises(CoopAPIError, match="COOP_SUBSCRIPTION_KEY is not set"):
            CoopSyncClient(api_key="")

    def test_get_headers_contains_subscription_key(self, client):
        """Headers should contain the default subscription key."""
        headers = client._get_headers()
        assert headers["Ocp-Apim-Subscription-Key"] == DEFAULT_SUB_KEY
        assert headers["Accept"] == "application/json"
        assert headers["User-Agent"] == "coopapp-ios-7.34"

    def test_search_recipes_builds_correct_payload(self, client):
        """Search should build correct payload with all filters."""
        with patch.object(client._client, 'post') as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"results": {"count": 0, "items": [], "facets": []}}
            mock_post.return_value = mock_response

            client.search(query="pasta", ingredients=["tomato"], category="Middag", limit=10)

            # Verify the call was made with correct URL and headers
            mock_post.assert_called_once()
            call_args = mock_post.call_args
            assert call_args[1]["json"]["query"] == "pasta"
            assert call_args[1]["json"]["filters"] is not None
            filters = call_args[1]["json"]["filters"]
            filter_names = [f["attributeName"] for f in filters]
            assert "ingredients" in filter_names
            assert "categories" in filter_names

    def test_search_recipes_empty_filters(self, client):
        """Search without filters should work."""
        with patch.object(client._client, 'post') as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"results": {"count": 0, "items": [], "facets": []}}
            mock_post.return_value = mock_response

            client.search()

            mock_post.assert_called_once()
            call_args = mock_post.call_args
            assert "filters" not in call_args[1]["json"]

    def test_get_recipe_by_id_builds_correct_url(self, client):
        """Get recipe should build correct URL."""
        with patch.object(client._client, 'get') as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"id": 123, "title": "Test"}
            mock_get.return_value = mock_response

            client.get_recipe_by_id(123)

            mock_get.assert_called_once()
            call_args = mock_get.call_args
            assert f"{RECIPE_DETAIL_BASE}/recipes/123?api-version={API_V1}" in call_args[0][0]
            assert call_args[1]["headers"]["Ocp-Apim-Subscription-Key"] == DEFAULT_SUB_KEY

    def test_get_recipes_by_external_ids_batch(self, client):
        """Bulk fetch must go per-id: upstream rejects recipeIds=a,b (400)."""
        with patch.object(client._client, 'get') as mock_get:
            def _resp(payload):
                m = MagicMock()
                m.status_code = 200
                m.json.return_value = payload
                return m

            mock_get.side_effect = [
                _resp({"id": 123, "name": "Recipe 1"}),
                _resp({"id": 456, "name": "Recipe 2"}),
            ]

            recipes = client.get_recipes_by_external_ids([123, 456])

            assert [r.id for r in recipes] == [123, 456]
            assert mock_get.call_count == 2
            urls = [c[0][0] for c in mock_get.call_args_list]
            assert all("recipeIds=" not in u for u in urls)

    def test_get_recipes_empty_list(self, client):
        """Empty list should return empty result."""
        result = client.get_recipes_by_external_ids([])
        assert result == []

    def test_401_raises_auth_error(self, client):
        """401 response should raise CoopAuthError."""
        with patch.object(client._client, 'get') as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 401
            mock_response.text = "Unauthorized"
            mock_get.return_value = mock_response

            with pytest.raises(CoopAuthError, match="Authentication required"):
                client.get_recipe_by_id(123)

    def test_404_raises_not_found(self, client):
        """404 response should raise CoopNotFoundError."""
        with patch.object(client._client, 'get') as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 404
            mock_response.text = "Not Found"
            mock_get.return_value = mock_response

            with pytest.raises(CoopNotFoundError, match="Recipe 123 not found"):
                client.get_recipe_by_id(123)

    def test_500_raises_api_error(self, client):
        """500 response should raise CoopAPIError."""
        with patch.object(client._client, 'get') as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 500
            mock_response.text = "Internal Server Error"
            mock_get.return_value = mock_response

            with pytest.raises(CoopAPIError, match="API error 500"):
                client.get_recipe_by_id(123)

    def test_connection_error_wrapped(self, client):
        """Connection errors should be wrapped in CoopConnectionError."""
        with patch.object(client._client, 'get') as mock_get:
            mock_get.side_effect = httpx.ConnectError("Connection failed")

            with pytest.raises(CoopConnectionError):
                client.get_recipe_by_id(123)

    def test_close_closes_client(self, client):
        """close() should close the underlying httpx client."""
        with patch.object(client._client, 'close') as mock_close:
            client.close()
            mock_close.assert_called_once()

    def test_context_manager(self):
        """Context manager should work."""
        with patch('httpx.Client') as mock_client_class:
            mock_client = MagicMock()
            mock_client_class.return_value = mock_client

            with CoopSyncClient(api_key="test") as client:
                assert client is not None

            mock_client.close.assert_called_once()
