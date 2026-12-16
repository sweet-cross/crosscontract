# The Submitter is the provider-side mirror of the Reader

`CrossSubmitter` is the **Data provider**'s entry point to the CROSS platform, the mirror
of `CrossReader` on the write side: constructed from credentials (or a `CrossClient`),
it turns a stored **Submission contract**, named, plus a delivered bundle into a complete
**Submission validation** in one call, and into a submission. It lives in
`services/submitter/`, not in `crossclient/`. See the *platform and its access layers* and
*Submission and extraction* sections of [GLOSSARY.md](../GLOSSARY.md) for the terms.

## Why it is not on the Client, and not on the Reader

The **Reader** is read-only, so the write path does not belong there. The **Client** is
the layer *beneath* this one: `CrossSubmitter` consumes a `CrossClient` exactly as
`CrossReader` does, and a `crossclient/services/` home would have inverted that. What
the two high-level layers have in common is that each serves one role over one Client —
**Data consumer** and **Data provider**.

This is also why it is not called `SubmissionClient`, the name it was proposed under:
GLOSSARY.md fixes **Client** as the lower-level access layer, and the `Submission*` prefix
already names the *offline* concepts — `SubmissionContract`, `SubmissionHandler` — every
one of which runs with no platform connection. `CrossSubmitter` groups it with
`CrossClient` and `CrossReader`, which is where the connected things live.

## Where it lives

`CrossSubmitter` lives in `services/submitter/`, beside the **Reader** in `services/reader/`
(ADR 0013): both stand on a `CrossClient`, so neither belongs in `crossclient/`. The offline
`SubmissionHandler` stays in `handlers/`, below the client, so the package layout keeps it
and its tests free of HTTP.

## Consequences worth knowing

- **The submitter validates nothing itself.** It passes the Submission contract's name
  through to the **Client**; the **Submission handler** runs the **Submission validation**
  (ADR 0011). Whether rows claimed by more than one target need a rule of their own stays
  open.
- **Extraction runs on the bundle as delivered, never on the coerced frame** returned by
  step 1. `submit` uploads the original bundle and the platform re-runs extraction on it,
  so a local pass over a locally-coerced frame would answer a question about data the
  platform never sees. Coercion can also change routing, since **Target** filters match a
  column's string form (ADR 0014).
- **The key flags default differently for a submission**; ADR 0011 gives the defaults and
  why.
