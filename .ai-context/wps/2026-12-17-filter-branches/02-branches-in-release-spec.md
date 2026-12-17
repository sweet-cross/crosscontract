# WP 02: Branches in the release spec

**Overview:** [00-overview.md](00-overview.md)
**Blocked by:** WP 01
**Status:** todo

## What to build

A **Release spec** declares branches per resource, as in the issue's YAML, and the
**Release adapter** fetches only those branches:

```yaml
branches:
  technology: [thermal]
aggregation:
  technology: 3
```

## Interface (draft)

```python
class FetchSpec(BaseModel):
    """Describes how to fetch a variable's data."""

    filters: dict[str, list[Any]] = Field(default_factory=dict)
    branches: dict[str, list[Any]] = Field(default_factory=dict)
    aggregation: AggregationSpec = Field(default_factory=dict)

    @property
    def get_data_kwargs(self) -> dict[str, Any]:
        """Return `{"filters": ..., "branches": ..., "aggregation": ...}`, each `None` when unset."""
```

## Acceptance criteria

- [ ] `FetchSpec` parses `branches` from YAML or a dict; omitted or empty, it yields
      `"branches": None` in `get_data_kwargs`.
- [ ] A non-empty `branches` reaches `get_data` unchanged through `get_data_kwargs`.
- [ ] `FetchSpec` stays declarative: no check against the platform; unknown columns or
      members fail only when `get_data` runs, as with `filters`.
- [ ] `docs/release/index.md` shows `branches` beside `filters` and `aggregation`.

## Notes

- Both callers that pass `get_data_kwargs` on (`contracts/fetching/fetch_spec.py` and
  `services/package_creator/_resolve_resource.py`) pick up `branches` without changes.
- ADR 0012 and the glossary's **Release spec** entry stay true.
- Area: `contracts/fetching/fetch_spec.py` and `test_fetch_spec.py`.
