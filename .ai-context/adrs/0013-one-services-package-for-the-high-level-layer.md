# One services/ package holds the high-level layer; the Registry becomes the Reader

Date: 2026-10-19

The packages that present the CROSS platform to a user live in one package,
`crosscontract/services/`, with one subpackage per job: `reader/` (`CrossReader` and its
variables), `submitter/` (`CrossSubmitter`) and `package_creator/` (`create_data_package`).
The read layer is the **Reader**, `CrossReader` in code; `CrossRegistry` remains as a
deprecated subclass whose constructor emits a `FutureWarning` naming `CrossReader` and
then delegates to it. The top level reads `contracts/`, `transformations/`,
`exceptions/`, `handlers/`, `crossclient/` and `services/`, with `services/` at the top
of the import graph AGENTS.md gives.

## Why

After ADRs 0010–0012 the lower layers were clear, but the high-level layer was spread
over three top-level packages doing one job: stand on a `CrossClient` and serve one kind
of work. One package keeps the top level small and every user-facing entry point in one
place.

**The name `services`** says "the things a user calls to get work done". It collides with
`crossclient/services/`, but users reach that only as `client.contracts` and
`client.submissions`; AGENTS.md documents the collision. Rejected: `access` (already
means something else to the team), `workers` (reads as concurrency), `workflows`
(inaccurate), `managers` (vague, and clashes with context managers), `api` / `client`
(suggest HTTP), `platform` (means the server).

**Folders named after their role object.** Calling the submitter folder `submitter`
rather than `submission` leaves two packages named `submission`, `contracts/submission/`
and `crossclient/services/submission/`. `package_creator` leaves room for
`create_data_package` to become a class.

**`CrossReader`, with `CrossRegistry` as its subclass.** "Reader" says what the class
does: it returns data frames. The new name holds the implementation, so removing the old
one later only deletes the subclass, and an old object still satisfies a `CrossReader`
hint. `CrossRegistry` warns with `FutureWarning` rather than `DeprecationWarning`, which
Python hides outside `__main__`, so users who build it inside their own modules still see
the warning. `CrossViewer`, after the backend's Viewer role, was rejected: "viewer"
suggests visualization, and the classes name jobs, not permissions.

## Consequences

- **No shims for deep import paths.** Code imports from the current packages only.
- **No re-exports between packages.** Each `services/` subpackage exports only its own
  names; everything else comes from its home package or from the root.
- **The root exports only the entry points** listed in AGENTS.md. `create_data_package`
  is not among them; import it from `crosscontract.services`.
