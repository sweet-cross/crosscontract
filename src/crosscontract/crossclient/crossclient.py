import atexit
from typing import Any

import httpx

from crosscontract.exceptions import AuthenticationError

from .exception_factory import raise_from_response
from .services import ContractService, SubmissionContractService

DEFAULT_URL = "https://backend.sweet-cross.ch"


class CrossClient:
    """HTTP client for the CROSS platform that logs in on construction.

    The client logs in when it is created, logs in again when its session expires,
    and logs out when it is closed. Use it as a context manager, or call `close()`
    when done. Contracts are reached through `contracts`, submission contracts
    through `submissions`.

    Examples:
        ```python
        from crosscontract import CrossClient
        from crosscontract.exceptions import AuthenticationError

        try:
            with CrossClient("user@example.com", "secret") as client:
                resource = client.contracts.get("my_contract")
        except AuthenticationError as exc:
            # The message lists what to check and the server's raw response.
            print(exc.message)
        ```

        An empty or `None` username or password raises `ValueError` before any
        request is sent.
    """

    def __init__(
        self,
        username: str,
        password: str,
        base_url: str = DEFAULT_URL,
        verify: bool = True,
    ) -> None:
        """Initialize the client with authentication.

        Args:
            username (str): The username for authentication.
            password (str): The password for authentication.
            base_url (str): If provided, use this domain instead of the default
                DEFAULT_URL.
                The domain must include the protocol (e.g., http:// or https://).
                Example: "http://example.com".
                Defaults to DEFAULT_URL: "https://backend.sweet-cross.ch".
                Trailing slashes are stripped internally.
            verify (bool): Whether to verify SSL certificates.
                Defaults to True.

        Returns:
            CrossClient: An instance of the authenticated client.

        Raises:
            ValueError: If `username` or `password` is empty or None.
            AuthenticationError: If the login fails.
        """
        if not username or not password:
            raise ValueError("Both username and password must be non-empty.")
        self._base_url = base_url.rstrip("/")  # Ensure no trailing slash
        self._username = username
        self._password = password
        self._verify = verify
        self._token = None

        # Create the client
        timeout = httpx.Timeout(10.0, connect=30.0, read=60.0, write=None)
        limits = httpx.Limits(max_connections=5, max_keepalive_connections=5)
        self._client = httpx.Client(
            base_url=self._base_url,
            verify=verify,
            timeout=timeout,
            limits=limits,
        )
        self._is_closed = False

        # ---- include services ----
        self.contracts: ContractService = ContractService(client=self)
        self.submissions: SubmissionContractService = SubmissionContractService(
            client=self
        )

        # authenticate upon initialization
        self.authenticate()

        # Register cleanup on interpreter shutdown
        atexit.register(self.close)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def __del__(self):
        # Best-effort cleanup during garbage collection
        try:
            self.close()
        except Exception:
            pass

    def __repr__(self):
        return f"CrossClient(base_url={self._base_url}, username={self._username})"

    def close(self):
        """Log out best-effort, then close the HTTPX client.

        A failing logout never raises. Closing an already closed client does nothing.
        """
        if self._is_closed:
            return
        if self._token:
            try:
                self._client.post("/user/auth/logout", timeout=5.0)
            except Exception:
                pass
        self._client.close()
        self._is_closed = True

    @staticmethod
    def _login_error_message(
        checks: list[str], details: str, lead: str = "Please check that:"
    ) -> str:
        """Build the message of a failed login: what to check, then technical details.

        Args:
            checks (list[str]): The points the user should check, one bullet each.
            details (str): The server's raw response, shown as technical details.
            lead (str, optional): The sentence after "Login failed.". Defaults to
                `"Please check that:"`.

        Returns:
            str: The multi-line message.
        """
        lines = [f"Login failed. {lead}"]
        lines += [f"  - {check}" for check in checks]
        lines += [
            "Technical details (please include them when reporting this problem):",
            f"  {details}",
        ]
        return "\n".join(lines)

    def authenticate(self) -> str:
        """Authenticate with the server and retrieve an access token.

        Returns:
            str: The authentication token.

        Raises:
            AuthenticationError: If the login fails. The message lists what to check
                and the server's raw response. `status_code` is the HTTP status, or
                None if the server could not be reached.
        """
        server_check = (
            "the URL of the server is correct (should be correct if not manually "
            f"changed): {self._base_url}"
        )
        try:
            response = self._client.post(
                "/user/auth/login",
                data={"username": self._username, "password": self._password},
            )
        except httpx.TransportError as exc:
            message = self._login_error_message(
                [server_check, "your network connection works"],
                f"{type(exc).__name__}: {exc}",
            )
            raise AuthenticationError(message) from exc

        if not response.is_success:
            status = response.status_code
            try:
                detail = response.json().get("detail")
            except (ValueError, AttributeError):
                detail = None
            details = f"HTTP {status}, {detail}" if detail else f"HTTP {status}"

            if detail == "LOGIN_BAD_CREDENTIALS":
                message = self._login_error_message(
                    [
                        "your username/email and password are correct",
                        "your account is active",
                        server_check,
                    ],
                    details,
                )
            elif detail == "LOGIN_USER_NOT_VERIFIED":
                message = self._login_error_message(
                    [
                        "your account is verified (follow the link in the "
                        "verification email)"
                    ],
                    details,
                )
            elif status >= 500:
                message = self._login_error_message(
                    [],
                    details,
                    lead="The server reported an internal error, which is not "
                    "caused by your credentials. Please try again later.",
                )
            else:
                message = self._login_error_message([server_check], details)
            raise AuthenticationError(message, status_code=status)

        token = response.json().get("access_token", "")
        self._token = token
        self._client.headers["Authorization"] = f"Bearer {self._token}"
        return token

    def request(self, method: str, endpoint: str, **kwargs: Any) -> httpx.Response:
        """Send an HTTP request to the specified endpoint.

        Args:
            method (str): The HTTP method (e.g., 'GET', 'POST').
            endpoint (str): The API endpoint to send the request to.
            **kwargs: Additional arguments to pass to the request.

        Returns:
            httpx.Response: The response from the server.

        Raises:
            RuntimeError: If the client is closed.
            AuthenticationError: If the login, or a new login after an expired
                session, fails.
        """
        if self._is_closed:
            raise RuntimeError(
                "Attempted to make a request with a closed CrossClient. Ensure you "
                "are performing all operations within the 'with' context block."
            )
        if not self._token:
            self.authenticate()
        response = self._client.request(method, endpoint, **kwargs)

        # try to get a new token if unauthorized
        if response.status_code == 401:
            # Token expired: Refresh and retry
            self.authenticate()

            # Re-issue the request with the new header (handled by self._client update)
            # We must recreate the request to pick up the new headers from the
            # client state
            response = self._client.request(method, endpoint, **kwargs)
        return response

    def post(self, endpoint: str, json: dict | None = None, **kwargs) -> httpx.Response:
        """Send a POST request to the specified endpoint."""
        return self.request("POST", endpoint, json=json, **kwargs)  # pragma: no cover

    def delete(self, endpoint: str, **kwargs) -> httpx.Response:
        """Send a DELETE request to the specified endpoint."""
        return self.request("DELETE", endpoint, **kwargs)  # pragma: no cover

    def get(self, endpoint: str, **kwargs) -> httpx.Response:
        """Send a GET request to the specified endpoint."""
        return self.request("GET", endpoint, **kwargs)  # pragma: no cover

    def get_items(self, endpoint: str, **kwargs: Any) -> list[dict[str, Any]]:
        """GET a list endpoint and return every entry of its `Page`.

        The request sends no `limit`, so the platform returns every entry in one
        `Page`; its `has_next` is ignored.

        Args:
            endpoint (str): The list endpoint to request.
            **kwargs: Additional arguments to pass to the request, such as `params`.

        Returns:
            list[dict[str, Any]]: The `items` of the `Page`.

        Raises:
            CrossClientError: If the response has an error status, raised through
                `raise_from_response`, e.g. `ResourceNotFoundError` on a 404.
        """
        response = self.get(endpoint, **kwargs)
        raise_from_response(response)
        return response.json()["items"]

    def patch(
        self, endpoint: str, json: dict | None = None, **kwargs
    ) -> httpx.Response:
        """Send a PATCH request to the specified endpoint."""
        return self.request("PATCH", endpoint, json=json, **kwargs)  # pragma: no cover
