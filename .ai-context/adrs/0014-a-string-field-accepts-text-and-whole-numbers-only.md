# A string field accepts text and whole numbers only

Date: 2026-11-29

A value reaching a `string` field is not coerced. Text passes unchanged, whole numbers
become their integer form (`2030` and `2040.0` become `"2030"` and `"2040"`), and every
other value, such as datetimes, booleans and numbers with a fraction, fails **Data
validation**. The **Schema** is agreed before any data is delivered: a file that breaks
it is rejected, and fixing it is the **Data provider**'s job, not something the package
guesses at.

A conversion is allowed only when the result has exactly one string form. `2030` can
only be `"2030"`; a date can be `"2030-01-01"`, `"01.01.2030"` or `"2030"`, and a boolean
`"True"` or `"1"`, so picking one means guessing a format. Only the **Target** that reads
the column knows the format, so parsing lives in that target's **Transformations**, which
only ever parse text.

The rule holds for every `string` field and every source format, because it applies to
the DataFrame after reading.

## Why

Coercion turned Excel date cells in a `string` field into `"2030-01-01 00:00:00"` and
passed; a later integer cast then turned each one into an epoch count, and the upload
failed at the database insert. A parquet column typed as a timestamp does the same, so
the problem sat in the schema check, not in a reader.

## Considered options

- **Readers load with the declared types.** Does nothing for parquet, which carries its
  own types, and a reader turning a date into text would need the format only the target
  knows.
- **Convert datetimes to one string form** (ISO 8601). Still a guess about what the
  provider meant, and a target wanting another format has to work around it.
- **Reject every non-string value, whole numbers included.** Excel stores years and codes
  as numbers by default, and a whole number needs no format, so rejecting it gains
  nothing.
- **Keep coercing.** Silently turns a type mismatch into plausible-looking wrong data.

## Consequences

- **Excel date cells in a `string` field are rejected**, and so are date-formatted
  headers of a wide sheet, which become a `string` field. Providers deliver them as
  text, in the format the target parses.
- **The rule applies to validation, not to extraction.** Targets are extracted from the
  bundle as delivered (ADR 0007), and target filters match the delivered value's string
  form: a `2000.0` in a float column passes the bundle check as `"2000"`, but a filter
  must still read `"2000.0"`.
- **Breaking.** Datetimes or booleans in a `string` field fail wherever they are
  validated.
- **Coercion is set per column, not on the schema.** Every other field type still
  coerces; only `string` columns opt out, since a schema-wide setting would override
  them.
- **The rejection rests on pandera's own string dtype check**, which reports every
  non-string value row by row; there is no element-wise check of our own.
- **The integer and number casts refuse datetime columns**, so a datetime reaching a
  cast by another route raises instead of becoming an epoch count.
