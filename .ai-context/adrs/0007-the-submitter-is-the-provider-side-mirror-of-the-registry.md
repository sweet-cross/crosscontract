# The Submitter is the provider-side mirror of the Reader

Date: 2026-09-04

`CrossSubmitter` is the **Data provider**'s entry point to the CROSS platform, the mirror
of the **Reader** on the write side. Built from credentials or a `CrossClient`, it takes
the name of a stored **Submission contract** and a **Bundle**, and runs the **Submission
validation** or submits the bundle.

## Why it is not on the Client, and not on the Reader

The **Reader** is read-only, so the write path does not belong there. The **Client** is
the layer beneath: `CrossSubmitter` stands on a `CrossClient` exactly as the Reader does,
and putting it in `crossclient/` would invert that. Each high-level layer serves one role
over one Client, the **Data consumer** or the **Data provider**.

It is not called `SubmissionClient`: **Client** names the lower layer, and the
`Submission*` prefix names the offline concepts, `SubmissionContract` and
`SubmissionHandler`, which run with no platform connection. `CrossSubmitter` sits with
`CrossClient` and `CrossReader`, the connected things.

## Where it lives

`CrossSubmitter` lives in `services/submitter/`, beside the **Reader** in
`services/reader/` (ADR 0013): both stand on a `CrossClient`. The offline
**Submission handler** stays in `handlers/`, below the client, so the package layout
keeps it and its tests free of HTTP.

## Consequences

- **The submitter validates nothing itself.** It passes the contract's name to the
  **Client**, and the **Submission handler** runs the **Submission validation**
  (ADR 0011). Whether rows claimed by more than one target need a rule of their own is
  open.
- **Extraction runs on the bundle as delivered, never on the coerced frame.** The
  platform re-runs extraction on the bundle it receives, so a local pass over a coerced
  frame would answer a question about data the platform never sees. Coercion can also
  change routing, since **Target** filters match a column's string form (ADR 0014).
- **The key flags default differently for a submission**; ADR 0011 gives the defaults
  and why.
