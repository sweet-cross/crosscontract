from unittest.mock import patch

import httpx
import pytest
import respx

from crosscontract import CrossClient
from crosscontract.exceptions import AuthenticationError, ResourceNotFoundError
from tests.crossclient.conftest import page

# Mock Data
TEST_ENDPOINT = "https://api.example.com/data"
LOGOUT_URL = "https://api.example.com/user/auth/logout"
SERVER_LINE = (
    "the URL of the server is correct (should be correct if not manually "
    "changed): https://api.example.com"
)


@respx.mock
def test_initial_authentication_success(client: CrossClient, login_url):
    """Test that the client authenticates lazily on the first request."""
    # Mock the login endpoint
    respx.post(login_url).mock(
        return_value=httpx.Response(200, json={"access_token": "token_123"})
    )
    # Mock the actual API endpoint
    respx.get(TEST_ENDPOINT).mock(
        return_value=httpx.Response(200, json={"data": "success"})
    )

    # Make the request
    response = client.get("/data")

    # Assertions
    assert response.status_code == 200
    assert response.json() == {"data": "success"}
    assert client._token == "token_123"
    assert respx.post(login_url).call_count == 1


@respx.mock
def test_token_refresh_flow(client: CrossClient, login_url):
    """
    Critical Test: Verify that a 401 triggers a re-auth and retry.

    Sequence we expect:
    1. First request -> 401 (Token expired)
    2. Client calls Login -> 200 (Get new token)
    3. Client retries request -> 200 (Success)
    """
    # We manually set a stale token to simulate a returning user
    client._token = "stale_token"
    client._client.headers["Authorization"] = "Bearer stale_token"
    # Define the mock behaviors
    login_route = respx.post(login_url).mock(
        return_value=httpx.Response(200, json={"access_token": "new_fresh_token"})
    )

    # We use a side_effect to return 401 first, then 200
    data_route = respx.get(TEST_ENDPOINT)
    data_route.side_effect = [
        httpx.Response(401),  # First call fails
        httpx.Response(200, json={"result": "recovered"}),  # Retry succeeds
    ]

    # Execute
    response = client.get("/data")

    # Assertions
    assert response.status_code == 200
    assert response.json() == {"result": "recovered"}

    # Check that we actually called login
    assert login_route.call_count == 1
    # Check that the client token was updated
    assert client._token == "new_fresh_token"
    # Check that the endpoint was called twice (initial fail + retry)
    assert data_route.call_count == 2


def test_context_manager():
    """Test that the context manager closes the client."""
    with patch("crosscontract.crossclient.crossclient.CrossClient.authenticate"):
        # Just ensure it doesn't crash
        with CrossClient("user", "pass", "https://api.example.com") as c:
            assert isinstance(c, CrossClient)

        # Verify underlying client is closed
        assert c._client.is_closed
        assert c._is_closed
        # using after close should raise error
        with pytest.raises(RuntimeError):
            c.get("/data")


def test_repr(client: CrossClient):
    """Test the __repr__ method of CrossClient."""
    repr_str = repr(client)
    assert "CrossClient" in repr_str
    assert client._username in repr_str
    assert client._base_url in repr_str


def test_del_closes_client(client: CrossClient):
    """Test that __del__ closes the client as a best-effort cleanup."""
    assert not client._is_closed

    client.__del__()

    assert client._is_closed
    assert client._client.is_closed


def test_del_swallows_exception_from_close(client: CrossClient):
    """Test that __del__ suppresses exceptions raised by close()."""
    with patch.object(client, "close", side_effect=RuntimeError("boom")):
        # Should not raise
        client.__del__()


class TestCredentialCheck:
    @pytest.mark.parametrize(
        ("username", "password"),
        [("", "pass"), ("user", None)],
        ids=["empty_username", "none_password"],
    )
    @respx.mock
    def test_empty_credentials_raise_before_any_request(
        self, username: str | None, password: str | None
    ) -> None:
        """An empty or None credential raises ValueError before any request."""
        with pytest.raises(ValueError):
            CrossClient(username, password, "https://api.example.com")
        assert respx.calls.call_count == 0


class TestLoginErrorMessages:
    @respx.mock
    def test_bad_credentials_message(self, client: CrossClient, login_url: str) -> None:
        """A bad-credentials login shows the full bad-credentials message."""
        respx.post(login_url).mock(
            return_value=httpx.Response(400, json={"detail": "LOGIN_BAD_CREDENTIALS"})
        )
        with pytest.raises(AuthenticationError) as exc_info:
            client.authenticate()

        assert exc_info.value.status_code == 400
        assert exc_info.value.message == (
            "Login failed. Please check that:\n"
            "  - your username/email and password are correct\n"
            "  - your account is active\n"
            f"  - {SERVER_LINE}\n"
            "Technical details (please include them when reporting this problem):\n"
            "  HTTP 400, LOGIN_BAD_CREDENTIALS"
        )

    @pytest.mark.parametrize(
        ("response", "expected", "server_line"),
        [
            (
                httpx.Response(400, json={"detail": "LOGIN_USER_NOT_VERIFIED"}),
                ["your account is verified", "HTTP 400, LOGIN_USER_NOT_VERIFIED"],
                False,
            ),
            (
                httpx.Response(302, headers={"location": "https://elsewhere.example"}),
                ["HTTP 302"],
                True,
            ),
            (httpx.Response(404), ["HTTP 404"], True),
            (
                httpx.Response(500, json={"detail": "boom"}),
                ["internal error", "try again later", "HTTP 500, boom"],
                False,
            ),
            (
                httpx.Response(418, json={"detail": "SOMETHING_NEW"}),
                ["HTTP 418, SOMETHING_NEW"],
                True,
            ),
        ],
        ids=["not_verified", "redirect", "404", "5xx", "unknown_code"],
    )
    @respx.mock
    def test_login_failure_messages(
        self,
        client: CrossClient,
        login_url: str,
        response: httpx.Response,
        expected: list[str],
        server_line: bool,
    ) -> None:
        """Each failure case lists its checks and the raw status and detail."""
        respx.post(login_url).mock(return_value=response)
        with pytest.raises(AuthenticationError) as exc_info:
            client.authenticate()

        message = exc_info.value.message
        assert exc_info.value.status_code == response.status_code
        assert message.startswith("Login failed.")
        assert "Technical details (please include them" in message
        for text in expected:
            assert text in message
        assert (SERVER_LINE in message) is server_line

    @respx.mock
    def test_transport_failure_raises_authentication_error(
        self, client: CrossClient, login_url: str
    ) -> None:
        """An unreachable server raises AuthenticationError from the httpx error."""
        respx.post(login_url).mock(side_effect=httpx.ConnectError("refused"))
        with pytest.raises(AuthenticationError) as exc_info:
            client.authenticate()

        assert exc_info.value.status_code is None
        assert isinstance(exc_info.value.__cause__, httpx.ConnectError)
        assert SERVER_LINE in exc_info.value.message
        assert "your network connection works" in exc_info.value.message
        assert "ConnectError: refused" in exc_info.value.message


class TestLogoutOnClose:
    @respx.mock
    def test_close_logs_out_once_with_token(self, auth_client: CrossClient) -> None:
        """close() logs out once with the bearer token; later calls send nothing."""
        logout = respx.post(LOGOUT_URL).mock(return_value=httpx.Response(204))

        auth_client.close()
        auth_client.close()
        auth_client.__del__()

        assert logout.call_count == 1
        assert logout.calls.last.request.headers["Authorization"] == "Bearer token_123"
        assert auth_client._client.is_closed
        assert auth_client._is_closed

    @pytest.mark.parametrize(
        "mock_kwargs",
        [
            {"return_value": httpx.Response(500)},
            {"side_effect": httpx.ConnectError("refused")},
        ],
        ids=["error_status", "transport_error"],
    )
    @respx.mock
    def test_failing_logout_does_not_raise(
        self, auth_client: CrossClient, mock_kwargs: dict[str, object]
    ) -> None:
        """A logout that fails still closes the client without raising."""
        logout = respx.post(LOGOUT_URL).mock(**mock_kwargs)

        auth_client.close()

        assert logout.call_count == 1
        assert auth_client._client.is_closed

    @respx.mock
    def test_close_without_token_sends_no_logout(self, client: CrossClient) -> None:
        """A client that never logged in sends no logout."""
        logout = respx.post(LOGOUT_URL).mock(return_value=httpx.Response(204))

        client.close()

        assert logout.call_count == 0
        assert client._client.is_closed


class TestGetItems:
    @respx.mock
    def test_returns_the_items_of_one_page_without_limit(
        self, auth_client: CrossClient
    ) -> None:
        """One request, params forwarded without `limit`; `has_next` is ignored."""
        route = respx.get(TEST_ENDPOINT)
        route.side_effect = [
            httpx.Response(200, json=page([{"a": 1}, {"a": 2}], has_next=True)),
            httpx.Response(200, json=page([{"a": 3}])),
        ]

        items = auth_client.get_items("/data", params={"project_name": "project1"})

        assert items == [{"a": 1}, {"a": 2}]
        assert route.call_count == 1
        assert dict(route.calls.last.request.url.params) == {"project_name": "project1"}

    @respx.mock
    def test_error_status_raises_mapped_error(self, auth_client: CrossClient) -> None:
        """A 404 raises `ResourceNotFoundError`."""
        respx.get(TEST_ENDPOINT).respond(404, json={"detail": "nope"})

        with pytest.raises(ResourceNotFoundError):
            auth_client.get_items("/data")
