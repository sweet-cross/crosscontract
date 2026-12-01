from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

SubmissionState = Literal[
    "received", "processing", "current", "superseded", "rejected", "failed"
]


FINAL_SUBMISSION_STATES: frozenset[SubmissionState] = frozenset(
    # `superseded` is not expected mid-wait; it is final, so it is
    # listed for robustness.
    {"current", "rejected", "failed", "superseded"}
)
"""The states in which a Submission is no longer being processed."""


class SubmissionContractEntryPayload(BaseModel):
    """A submission contract as the CROSS platform returns it when read by name.

    Carries the overview fields and, under `contract`, the stored submission
    contract as a raw dict.
    """

    name: str
    project_name: str
    title: str
    description: str
    tags: list[str]
    allow_submissions: bool
    contract: dict[str, Any]


class FailureRow(BaseModel):
    """One failing value of a check, condensed, with the target it ran on."""

    target: str = Field(..., description="The name of the target the check ran on")
    schema_context: str = Field(..., description="The pandera schema context")
    column: str | None = Field(..., description="The failing column, if any")
    check: str = Field(..., description="The check that failed")
    check_description: str | None = Field(
        None, description="A plain-English description of the check"
    )
    check_number: int | None = Field(..., description="The position of the check")
    failure_case: Any = Field(..., description="The failing value")
    index: int | None = Field(
        ..., description="The index of the first row the value failed in"
    )
    count: int = Field(..., description="How often the failing value occurs")


class CheckSummary(BaseModel):
    """The totals of one failed check on one column of one target."""

    target: str = Field(..., description="The name of the target")
    column: str | None = Field(..., description="The column the check ran on")
    check: str = Field(..., description="The check that failed")
    check_description: str | None = Field(
        None, description="A plain-English description of the check"
    )
    affected_rows: int = Field(..., description="The number of rows that failed")
    distinct_failure_cases: int = Field(
        ..., description="The number of distinct failing values"
    )
    listed_failure_cases: int = Field(
        ..., description="The number of failing values listed as failure rows"
    )


class ProcessingError(BaseModel):
    """One error that ended a Submission's processing."""

    type: str = Field(..., description="The type of the error")
    message: str = Field(..., description="The error message")
    failures: list[FailureRow] | None = Field(
        None, description="The condensed failing values"
    )
    checks: list[CheckSummary] | None = Field(
        None, description="The totals per failed check"
    )
    unclaimed_rows: list[dict[str, Any]] | None = Field(
        None, description="Bundle rows no target claims"
    )
    unclaimed_total: int | None = Field(
        None, description="The total number of unclaimed rows"
    )


class ProcessingOutcome(BaseModel):
    """What processing a Submission produced."""

    row_counts: dict[str, int] | None = Field(
        None, description="The number of rows stored per target"
    )
    replace_key_values: dict[str, Any] | None = Field(
        None,
        description=(
            "The replace-key values identifying the slice the submission wrote"
        ),
    )
    replaces: UUID | None = Field(
        None,
        description=(
            "The uuid of the submission whose rows were replaced; it may name a "
            "submission that has since been deleted"
        ),
    )
    errors: list[ProcessingError] | None = Field(
        None, description="The errors that ended processing"
    )


class Submission(BaseModel):
    """A submission on the CROSS platform: what was uploaded, by whom, and its state.

    Holds metadata only, not the uploaded file. `state` is `received` right
    after the upload, `processing` while the platform works on it, and ends as
    `current` (valid and stored), `rejected` (invalid, nothing stored) or
    `failed` (a platform error, nothing stored). A `current` submission becomes
    `superseded` once a newer submission replaces its data.
    """

    uuid: UUID = Field(..., description="The public identifier of the submission")
    submission_contract_name: str = Field(
        ...,
        description="The name of the submission contract the bundle was submitted for",
    )
    project_name: str = Field(
        ...,
        description="The name of the project owning the submission contract",
    )
    submitted_by: str = Field(
        ...,
        description="The username of the submitter",
    )
    original_filename: str = Field(
        ..., description="The file name as sent by the client"
    )
    size: int = Field(..., description="The size of the uploaded file in bytes")
    hash: str = Field(..., description="The SHA-256 hex digest of the uploaded file")
    state: SubmissionState = Field(
        ..., description="The processing state of the submission"
    )
    created_at: datetime = Field(..., description="When the submission was received")
    processing_outcome: ProcessingOutcome | None = Field(
        None,
        description=(
            "What processing produced: what a `current` or `superseded` "
            "submission wrote, the errors of a `rejected` one. Only filled by "
            "`get_submission_report`; `None` while `received` or `processing` and "
            "for `failed`"
        ),
    )
