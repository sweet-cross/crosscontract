from collections.abc import Iterator
from unittest.mock import patch

import pytest

from crosscontract.crossclient import CrossClient
from crosscontract.crossclient.services.contract.contract_service import ContractService

# Shared Constants
BASE_URL = "https://api.example.com"
LOGIN_URL = f"{BASE_URL}/user/auth/login"
USERNAME = "testuser"
PASSWORD = "secretpassword"


def page(items: list[dict], has_next: bool = False) -> dict:
    """Wrap items in the server's `Page` envelope, as returned without `limit`."""
    return {
        "items": items,
        "total": len(items),
        "skip": 0,
        "limit": None,
        "has_next": has_next,
    }


@pytest.fixture
def base_url():
    return BASE_URL


@pytest.fixture
def login_url():
    return LOGIN_URL


@pytest.fixture
def client() -> Iterator[CrossClient]:
    """Fixture to provide a fresh (unauthenticated) client.

    Yields:
        CrossClient: A client against the test server, with login patched out.
    """
    with patch("crosscontract.crossclient.crossclient.CrossClient.authenticate"):
        c = CrossClient(USERNAME, PASSWORD, BASE_URL)
    yield c
    # Clear the token first, so closing sends no logout to the unmocked test server.
    c._token = None
    c.close()


@pytest.fixture
def service(auth_client):
    """Fixture to provide the ContractService using the authenticated client."""
    return ContractService(auth_client)


@pytest.fixture
def auth_client(client):
    """
    Fixture to provide a pre-authenticated client.
    This bypasses the actual login call by manually setting variable logic,
    which is sufficient for testing downstream services.
    """
    client._token = "token_123"
    client._client.headers["Authorization"] = "Bearer token_123"
    yield client
