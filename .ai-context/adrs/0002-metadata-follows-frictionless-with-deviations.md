# Contract metadata follows Frictionless, with deliberate deviations

Date: 2026-06-10

A contract's provenance and licensing metadata (`contributors`, `sources`, `licenses`)
follows the [Frictionless Data](https://specs.frictionlessdata.io/) vocabulary, so the
schema interoperates with the wider ecosystem, but departs from it on purpose. Do not
"fix" these back toward strict Frictionless:

- **Resource-level scope.** Frictionless puts `contributors` on the data package (and
  `sources` / `licenses` on package and resource). CROSS attaches all three to the
  contract, so each contract carries its own provenance and licensing.
- **`licenses` describes the data, not the contract document.** As in Frictionless, it is
  informational, not legally binding.
- **A narrower `role` set**: `author`, `maintainer`, `contributor` (Frictionless also
  allows `publisher` and `wrangler`).
- **No extra fields.** A misspelled key fails validation rather than being dropped.

## Two layers: curated models and the faithful mirror

The deviations belong to the curated CROSS models a contract uses (`Contributor`,
`Source`, `License`). The internal **Frictionless descriptor** package is a faithful,
permissive mirror of the standard: it accepts unknown keys and the full `role` set, so
arbitrary Frictionless descriptors round-trip without loss. Each curated model is a
narrowed subclass of its mirror class.

Narrow only in the subclass. Using the mirror classes in place of the curated models
would re-admit extra fields and the wider `role` set; pushing CROSS deviations into the
mirror would make it an unfaithful copy of the standard.
