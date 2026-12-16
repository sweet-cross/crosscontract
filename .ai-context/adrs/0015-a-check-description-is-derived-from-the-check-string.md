# A check description is derived from the check's identifying string

Date: 2026-11-29

A failure report gives each failed **Check** a **Check description**, a plain-English
sentence for submitters. It is derived from the string that identifies the check (ADR
0006) when the report is parsed, and falls back to that string when no description is
known; the string stays the stable identifier.

Attaching the description when the check is built was rejected. Pandera's `error` would
replace the identifier, its `description` never reaches the report, and pandera adds
checks of its own (dtype, nullability, uniqueness, column presence) that no derivation
here builds, so a mapping from the check string was needed either way.

## Consequences

- **Every new check needs an identifying string that carries its values, and a
  description rule** (AGENTS.md, *Workflow reminders*). Without one it reaches users as
  its raw string.
- **The key checks' descriptions read the label set at Derivation and the closing phrase
  of each failure message**, a third party to the coupling ADR 0006 describes.
