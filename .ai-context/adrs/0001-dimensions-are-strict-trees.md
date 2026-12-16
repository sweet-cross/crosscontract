# Hierarchical Dimensions are strict trees with mandatory `other` entries

Date: 2026-06-10

Every hierarchical **Dimension** is a strict tree: each member references exactly one
parent at the level above (level 0 has none), and each sibling group, the members sharing
one parent or the roots, carries a catch-all `other` / `<parent_id>_other` member for
uncategorised data. This makes the **Sum invariant** hold, so consumers can aggregate
freely across any combination of dimensions without reasoning about overlap.

## Consequences

- **Dimensions do not reference other dimensions.** Many-to-many or cross-dimension
  relationships would need a separate bridging-table concept.
- **The `other` entries are not cosmetic.** They make the invariant total rather than
  approximate.
- **The invariant covers a dimension's own table only.** Fact data can still double-count
  by reporting a member beside its own descendants; ADR 0009 covers that half and relies
  on the `other` entries for its remedy.
