# WP 01: List endpoints read the `Page` envelope through `CrossClient.get_items`

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** None (can start immediately)
**Status:** todo

## What to build
Against the current platform, `client.contracts.get_list()`, `client.contracts.overview()` (and with it `CrossReader`) and `client.submissions.get_project_current_submissions()` work again. Every list request goes through one public `CrossClient` method that sends no `limit` and returns the entries of the `Page`.

## Interface (draft)
```python
class CrossClient:
    def get_items(self, endpoint: str, **kwargs: Any) -> list[dict[str, Any]]:
        """GET a list endpoint and return every entry of its Page; sends no `limit`."""
```

## Acceptance criteria
- [ ] `CrossClient.get_items` returns the `items` of a mocked `Page`, sends no `limit` parameter, and raises through `raise_from_response` on an error status.
- [ ] `ContractService.get_list`, `ContractService.overview`, the submission contract listing, `list_submissions` and `get_project_current_submissions` all call `get_items`; none reads `response.json()` for a list any more.
- [ ] `page()` lives in `src/tests/crossclient/conftest.py` and is imported by the contract and submission service tests.
- [ ] The `get_list`, `overview` and `PROJECT_OVERVIEW_URL` tests mock the `Page` shape; the `overview` test asserts the DataFrame's columns are the entries' fields.
- [ ] The existing submission contract listing and `list_submissions` tests pass without changing what they assert.
- [ ] AGENTS.md's design rule "List requests send no `limit`" points to `CrossClient.get_items` as its home.

## Notes
- Applies the overview decisions *One public list reader*, *All list readers move to it* and *`has_next` is ignored*.
- Touches `crossclient/crossclient.py` (next to `get`), `crossclient/services/contract/contract_service.py`, `crossclient/services/submission/submission_service.py`, and their tests plus `test_crossclient.py`.
