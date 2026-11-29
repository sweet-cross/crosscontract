# A string field accepts text and whole numbers only

A value reaching a `string` field is no longer coerced. Text passes unchanged, whole
numbers become their integer form (`2030` and `2040.0` become `"2030"` and `"2040"`), and
every other value — datetimes, booleans, numbers with a fraction — fails **Data
validation**. The **Schema** is the contract agreed before any data is delivered: a file
that breaks it is rejected, and fixing it is the **Data provider**'s job, not something
the package guesses at.

The rule follows one line: a conversion is allowed only when the result has exactly one
string form. `2030` can only be `"2030"`. A date can be `"2030-01-01"`,
`"2030-01-01 00:00:00"`, `"01.01.2030"` or `"2030"`, and a boolean `"True"`, `"true"` or
`"1"`; picking one means guessing a format. The format is known only to the **Target**
that reads the column, so it lives in that target's **Transformations**
(`ParseDatetimeColumn`, `CastColumn`), which only ever parse text.

The rule holds for every `string` field in the package, not only a **Submission
contract**'s bundle — target validation and `ContractResource.add_data` included — and
for every source format alike, because it is applied to the DataFrame, after reading.

## Why it was needed (#148)

An Excel bundle declared `timestamp` as `string`, but its cells were Excel dates. The
coercing schema check turned them into `"2030-01-01 00:00:00"` and passed, the targets
were extracted from the uncoerced bundle, and `cast_column(..., "integer")` turned each
datetime into microseconds since 1970. The upload then failed at the database insert. The
same happens with a parquet file whose column is typed as a timestamp, so the problem
sits in the schema check, not in the Excel reader.

## Considered options

- **Readers load with the declared types** (a `dtype` per field, as `read_csv` and
  `read_excel` take it). It does nothing for parquet, which carries its own types, and a
  reader turning a date cell into text would need the format only the target knows.
- **Convert datetimes to one defined string form** (ISO 8601) in the schema check. It
  keeps Excel files with date cells working, but it is still a guess about what the
  provider meant, and a target that wants another format has to work around it.
- **Reject every typed value that is not a string**, whole numbers included. The simplest
  rule to state, but Excel stores years and codes as numbers by default, so every
  provider would have to format them as text. A whole number needs no format, so
  rejecting it gains nothing.
- **Coercing as before.** Silently turns a type mismatch into plausible-looking wrong
  data.

## Consequences

- **Excel date cells in a `string` field are rejected**, and so are date-formatted
  headers of a wide sheet, which the reader melts into a `string` field. The provider
  delivers them as text, in the format the target parses.
- **The rule applies to validation, not to extraction.** Targets are still extracted
  from the bundle as delivered (ADR 0007), and `Target.filters` match the delivered
  value's string form. A `2000.0` in a `float64` bundle column passes the bundle check as
  `"2000"`, but a target filter must still read `"2000.0"`. Whether extraction should
  run on the coerced bundle instead is an open question (#152).
- **It is a breaking change.** Data that passed before — datetimes or booleans put into a
  `string` field — now fails, wherever it is validated.
- **Coercion is set per column, not on the schema.** Every other field type still coerces
  (`"2030"` from a CSV still becomes an integer); only `string` columns opt out, because a
  schema-wide flag overrides the columns and coercion would turn any value into a string
  before the check could see it.
- **The rejection rests on pandera's own `str` dtype check**, which from pandera 0.36
  reports every value that is not a string, row by row, on pandas 2 and 3 alike — on
  pandas 2, where `str` is a plain `object` column, too. That is why the pandera minimum
  is 0.36 and there is no element-wise check of our own. The failure is labelled with the
  dtype (`dtype('str')` on pandas 2, `dtype('string[pyarrow]')` on pandas 3).
- **`cast_column` refuses datetime columns** for `integer` and `number`, so a datetime
  that reaches a cast by another route raises instead of becoming an epoch count.
