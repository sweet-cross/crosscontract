# CrossSubmitter

The `CrossSubmitter` is the data provider's entry point to the CROSS platform. It
validates a data bundle, submits it, and follows the Submission while the platform
processes it.

A bundle is one file carrying the data of many variables. What it must look like, and
how it is split into the contracts of its variables, is described by a **submission
contract** stored on the platform. The submitter refers to that submission contract by
its name; you do not need a local copy.

```python
from crosscontract import CrossSubmitter

submitter = CrossSubmitter(username="me@example.org", password="...")
```

Like the `CrossReader`, it can also be built from an existing client:
`CrossSubmitter(client=client)`.

## Validating a bundle

Validate a bundle before you submit it. `validate_submission` takes a DataFrame,
`validate_submission_file` a path:

```python
submitter.validate_submission("my_contract", df)
submitter.validate_submission_file("my_contract", "data.xlsx")
```

The file is read according to its extension: `.csv`, `.parquet`, or `.xls`, `.xlsx`,
`.xlsm` and `.ods` for an Excel workbook, which is read as the submission contract
describes. Any other extension raises a `ValueError`.

Validation runs three steps and stops at the first that fails:

1. The bundle against the submission contract's own schema
   (`SchemaValidationError`).
2. Rows that no target claims (`UnclaimedRowsError`).
3. Every target's data against the contract it names, including the foreign keys
   against the values already stored on the platform (`TargetValidationError`, with
   one error per failing target).

On success it returns the validated data, one DataFrame per target.

Validation here is advisory: it sees only what you may read, and the platform validates
the bundle again when it processes it, so a Submission can still be rejected.

## Submitting a bundle

`submit` and `submit_file` validate the bundle first and upload it only if validation
passes. The bundle is always uploaded as a parquet file, whatever format it was read
from.

```python
submission = submitter.submit_file("my_contract", "data.xlsx")
submission.state  # "received"
```

The platform processes a Submission asynchronously. Without waiting, the returned
`Submission` is in state `received`. Pass `wait=True` to return only once processing has
finished, and `verbose=True` to print the progress while waiting:

```python
from crosscontract.exceptions import SubmissionTimeoutError

try:
    submission = submitter.submit_file(
        "my_contract", "data.xlsx", wait=True, verbose=True
    )
except SubmissionTimeoutError as error:
    # The upload succeeded; keep waiting on the same Submission.
    submission = submitter.wait_until_processed(error.uuid, timeout=900)
```

To validate with other settings than the defaults, call `validate_submission` with the
flags you need and then submit with `validate=False`.

## Following a Submission

A Submission moves through these states:

| State | Meaning |
| --- | --- |
| `received` | Uploaded, not yet processed |
| `processing` | The platform is working on it |
| `current` | Valid and stored |
| `rejected` | Invalid; nothing was stored |
| `failed` | A platform error; nothing was stored |
| `superseded` | Was `current`, until a newer Submission replaced its data |

`current`, `rejected`, `failed` and `superseded` are final. A `rejected` or `failed`
Submission is returned, not raised, so check its `state`:

```python
submission = submitter.wait_until_processed(submission, verbose=True)

if submission.state == "rejected":
    print(submission.processing_outcome.errors)
```

Any Submission can be looked up later by its uuid:

- `get_submission_report(uuid)` returns the Submission with its `processing_outcome`:
  the rows stored per target for a `current` one, the failures for a `rejected` one.
- `get_submission_file(uuid)` returns the uploaded file as bytes.

## Validating against a local submission contract

To check a bundle against a `SubmissionContract` you hold locally, for example one you
are still drafting, bind the contract and the bundle in a `SubmissionHandler` and call
`validate_submission`. The target contracts the bundle is split into are read from the
platform through a `CrossContractResolver`:

```python
from crosscontract import CrossClient, SubmissionContract
from crosscontract.crossclient import CrossContractResolver
from crosscontract.handlers import SubmissionHandler

client = CrossClient(username="me", password="secret")
contract = SubmissionContract.from_file("my_submission_contract.yaml")

handler = SubmissionHandler(contract, df)
handler.validate_submission(CrossContractResolver(client.contracts))
```

To check only the bundle itself, without a client or a resolver, call
`validate_bundle`. It checks the bundle against the submission contract's own schema,
then raises `UnclaimedRowsError` for rows that no target claims. The targets are not
validated:

```python
SubmissionHandler(contract, df).validate_bundle()
```

If the bundle arrives as an Excel workbook, read it into a frame first with
`read_excel_bundle(contract, filename)` from `crosscontract.handlers`. This works for
every submission contract: without an `excel_processor`, the first sheet is read as
one long sheet.

See the [API reference](../reference/submitter.md) for full signatures.
