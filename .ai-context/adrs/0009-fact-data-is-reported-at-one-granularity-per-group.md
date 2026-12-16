# Fact data is reported at one granularity per group

Date: 2026-09-10

Within one group of otherwise identical rows, the **Members** a fact table reports for a
**Dimension** must form an antichain: no member present may be a proper ancestor of
another present. A group is the row's primary key minus the dimension column being
judged.

ADR 0001 gives the **Sum invariant** for a dimension's own table. This is its fact-side
half: a valid dimension does not stop a **ValueVariable** from reporting `(A, 2030, ch,
100)` beside `(A, 2030, ch_ag, 30)`, and summing the region then counts the 30 twice. The
rule prevents such rows instead of cleaning them up afterwards.

## Why an antichain and not one level

`ch` at level 0 beside `de_bavaria` at level 1 in one group is normal: different
branches, each reported at the granularity it was measured at. Members on different
branches cannot double-count each other; only ancestry within a branch is a defect.

## Why the group and not the whole column

Scenario A reporting `ch` while scenario B reports `ch_ag` and `ch_other` is legal: each
group sums correctly on its own. Two models are alternative estimates of one quantity,
never additive parts of it, so a column-wide rule would reject a normal shape. This is
the point most likely to be argued again.

## Why the group is the primary key minus the dimension column

ADR 0008 makes every field outside a ValueVariable's key numeric, so a dimension column,
or any other non-numeric axis, is always in the key. Removing the judged column leaves
exactly the rows that ought to be comparable.

The tempting alternative, trusting a key that may miss a distinguishing column because
the primary-key check would catch it, is wrong here: two rows differing in an unkeyed
attribute *and* the dimension column have distinct keys, so nothing fires, yet they
collapse into one group and legitimate data is rejected. That is why only a
ValueVariable gets this check; a **General** contract may carry unkeyed attributes.

## Why the aggregate row is reported

`ch` fails because `ch_ag` is present, not the reverse. The aggregate is the row the
submitter has to act on: remove it, or complete the detail beneath it. ADR 0001's
`<parent_id>_other` member makes completing a partial split always possible.

## Consequences

- **A behaviour change for submitters.** Anyone reporting an aggregate beside partial
  detail is rejected from then on.
- **The default differs by entry point, on purpose.** The check is off by default on a
  **Contract**'s data validation and the client's, so an existing uploader opts in when
  ready, and on by default for a **Submission validation**, which is the strictest gate
  and had no installed base. This is the grace period, and why there is no warn mode. Do
  not align the defaults without deciding this again.
- **The check sees the rows under validation only.** A violation split across two
  uploads, the aggregate stored and the detail arriving now, is not caught: that would
  cost a wide read of stored rows and a second kind of message.
- **The client-side result is advisory** (ADR 0005); the platform re-validates on
  ingest.
- **A flat Dimension is never checked.** A **FlexibleDimension** has no hierarchy, and
  most ValueVariables reference one, so a looser type test would derive a useless check
  on almost every contract.
