"""Shared test fixtures for coop-api tests."""

import pytest
from unittest.mock import AsyncMock, MagicMock

import aiohttp


@pytest.fixture
def mock_session():
    """Create a mock aiohttp ClientSession.

    ClientSession.request and ClientSession.get are SYNCHRONOUS methods
    that return async context managers. So we use MagicMock (not AsyncMock).
    """
    session = MagicMock(spec=aiohttp.ClientSession)
    return session


class MockResponse:
    """Mock aiohttp response that works as async context manager."""
    def __init__(self, status=200, json_data=None, text_data=""):
        self.status = status
        self.headers = {"Content-Type": "application/json"}
        self._json_data = json_data or {}
        self._text_data = text_data

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return None

    async def json(self):
        return self._json_data

    async def text(self):
        return self._text_data


@pytest.fixture
def mock_response():
    """Create a mock aiohttp response."""
    return MockResponse()


@pytest.fixture
def mock_token_response():
    """Create a mock token response."""
    return MockResponse(json_data={
        "token": "test-access-token",
        "expires_in": 3600,
    })