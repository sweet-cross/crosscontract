# Release is a contract → Frictionless adapter, with no bespoke descriptor classes

Date: 2026-06-16

The **Release adapter** turns CROSS **Contracts** into a Frictionless **Data Package**,
following a **Release spec** for how each resource's data is obtained. It fetches through
the **Reader**, overlays the spec, and writes a zip. Its output is the faithful,
permissive **Frictionless descriptor** models directly; there are no CROSS-specific
descriptor classes.

## Why

The release should be Frictionless-compliant by construction. A parallel, CROSS-strict
descriptor hierarchy duplicated the metadata models and re-admitted a supplied schema on
egress, which collided with dimension rigidity. Emitting the standard models removes
both problems.

The one CROSS restriction that matters, a correct file description, sits where it cannot
be violated: the spec chooses `format`, csv or parquet only, and the adapter derives
`path` (a flat `<name>.<ext>`) and `profile` from it, so a filename and format cannot
disagree.

## Consequences

- **Resource metadata overrides, package metadata is authored.** A resource's metadata
  defaults from its **Contract** and is overridden field by field by the spec; a package
  has no contract to default from, so its metadata is authored whole.
- **Dimension schemas come from the platform.** Every contract is fetched through the
  **Reader**, which regenerates a **Dimension**'s rigid schema from its template; the
  adapter embeds that schema, never one taken from a local contract.
- **`encoding` is fixed at `utf-8`** and not part of the spec.
- **The output is one zip** at a path the caller chooses, carrying the descriptor as
  `datapackage.json` and as a human-readable `datapackage.yaml`.
- **A release yields at least one non-empty resource.** Resources whose data is empty
  are warned about and skipped; if every resource is skipped, the adapter raises rather
  than writing an empty package.
