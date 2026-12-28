# coop-api System Overview

coop-api is a Python library (requires Python >=3.10) that provides shared Coop Sverige API clients. It ships two HTTP clients: CoopSyncClient (httpx, sync, for MCP) and CoopAsyncClient (aiohttp, async, for Home Assistant). Public endpoints need only the Ocp-Apim-Subscription-Key header; authenticated endpoints need a session cookie plus a Bearer token (token fetched via TOKEN_URL using the cookie). Models are dataclasses with from_dict/to_dict; config constants live in config.py; errors use a CoopAPIError hierarchy (CoopAuthError, CoopConnectionError, CoopRateLimitError, CoopValidationError, CoopNotFoundError).

The .mindmodel/ directory contains one constraint file per constraint (stack/, architecture/, patterns/, style/, domain/), plus manifest.yaml listing all files.

Key findings: upstream quirks are handled explicitly (query truncation to 200 chars, limit bounds 1-50, direct vs quickSearch wire names, attribute object envelope, comma-joined recipeIds rejected, per-URL subscription key selection, User-Agent rules for proxy.api.coop.se, tolerant JSON body reading, 404-as-not-found in specific methods, redaction of socialSecurityNumber in CustomerData.to_dict).
