# Coop API – Async & Sync Python Client for Coop Sverige

[![PyPI version](https://img.shields.io/pypi/v/coop-api.svg)](https://pypi.org/project/coop-api/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Typed](https://img.shields.io/badge/typing-typed-008A14.svg)](https://github.com/Esspel/coop-api)

A shared Python library for interacting with Coop Sverige's APIs. This library provides both async and sync clients for use in Home Assistant integrations and MCP servers.

## Ecosystem & Projects Using `coop-api`

- **[Coop Sverige MCP Server](https://github.com/Esspel/mcp_coop_sverige)** – Connect Coop recipes, shopping lists, and offers to Claude Desktop, Cursor, and ChatGPT.
- **[Coop Sverige for Home Assistant](https://github.com/Esspel/ha_coop_sverige)** – HACS integration for Coop shopping lists (Todo), bonus points, and Lovelace cards.

## Features

- **Async Client** (`CoopAsyncClient`) - For Home Assistant integrations using `aiohttp`
- **Sync Client** (`CoopSyncClient`) - For MCP servers using `httpx`
- **Typed Data Models** - Pydantic-compatible dataclasses for all API responses
- **Centralized Error Handling** - Consistent exception hierarchy
- **Automatic Token Management** - Handles authentication token refresh
- **Subscription Key Management** - Automatic key selection per API domain

## Installation

```bash
pip install coop-api
```

Or for development:

```bash
pip install -e ./coop-api
```

## Usage

### Async Client (Home Assistant)

```python
from coop_api import CoopAsyncClient
import aiohttp

async with aiohttp.ClientSession() as session:
    client = CoopAsyncClient(
        session=session,
        session_cookie="your_session_cookie",
        subscription_key="your_subscription_key"  # Optional, uses default if not provided
    )
    
    # Get loyalty balance
    balance = await client.get_loyalty_balance()
    print(f"Member ID: {balance.member_id}")
    print(f"Total Points: {balance.total_points}")
    
    # Get shopping lists
    lists = await client.get_shopping_lists()
    for lst in lists:
        print(f"List: {lst.name} ({lst.total_items} items)")
    
    # Search recipes
    recipes = await client.search_recipes(query="pasta", categories=["Huvudrätt"])
    for recipe in recipes.items:
        print(f"Recipe: {recipe.name} ({recipe.servings} portions)")
```

### Sync Client (MCP Server)

```python
from coop_api import CoopSyncClient

with CoopSyncClient(api_key="your_subscription_key") as client:
    # Search recipes
    result = client.search(query="tacos", ingredients=["köttfärs"], limit=10)
    for recipe in result.items:
        print(f"{recipe.name} - {recipe.url}")
    
    # Get full recipe details
    detail = client.get_recipe_by_id(recipe.external_id)
    for ingredient in detail.ingredients:
        print(f"  {ingredient.quantity} {ingredient.unit} {ingredient.name}")
```

## API Coverage

| Domain | Endpoints | Models |
|--------|-----------|--------|
| **Loyalty/Bonus** | Balance, Yearly Summary, Timeline | `LoyaltyBalance`, `LoyaltySummary`, `LoyaltyTimeline` |
| **Shopping Lists** | CRUD lists, CRUD items, Batch actions | `ShoppingList`, `ShoppingListItem`, `ShoppingListAction` |
| **Personal Offers** | List offers, Activate offer, Add to list | `PersonalOffer` |
| **Stores** | Favorite stores, Nearby stores, Store info, Deals | `Store`, `StoreInfo`, `Deal`, `SortingGroup` |
| **Recipes** | Search, Detail by ID, Batch detail | `RecipeSearchResult`, `RecipeDetail`, `RecipeIngredient` |
| **Purchase History** | Monthly history | `PurchaseHistory`, `PurchaseHistoryEntry` |

## Configuration

The library uses these default subscription keys (discovered from network traffic):

- **Default**: `3becf0ce306f41a1ae94077c16798187` - Used for most APIs
- **Receipt/Shopping Lists**: `1859ada0cc7f4a60b6b9a60a60adc75d` - For shopping list APIs
- **Stores**: `f3f6b13120404943b4258d17a9cdf45a` - For store APIs

You can override by providing a custom `subscription_key` when creating the client.

## Error Handling

```python
from coop_api import (
    CoopAPIError,
    CoopAuthError,
    CoopConnectionError,
    CoopRateLimitError,
)

try:
    balance = await client.get_loyalty_balance()
except CoopAuthError:
    # Session cookie expired or invalid
    pass
except CoopConnectionError:
    # Network issue
    pass
except CoopAPIError as e:
    # Other API errors
    print(f"API Error: {e.status_code} - {e}")
```

## Development

```bash
# Install dev dependencies
pip install -e "coop-api[dev]"

# Run tests
pytest

# Lint
ruff check .

# Type check
mypy src/coop_api
```

