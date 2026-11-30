from datetime import datetime
from uuid import UUID

import pandas as pd
import pytest
from pydantic import ValidationError as PydanticValidationError

from crosscontract.contracts import TableSchema
from crosscontract.contracts.submission import SubmissionContract
from crosscontract.crossclient.services.submission.schemas import (
    FailureRow,
    Submission,
    SubmissionContractEntryPayload,
)
from crosscontract.exceptions import SchemaValidationError

from .conftest import entry_response, submission_response


class TestPayload:
    def test_parses_entry_response(self, contract: SubmissionContract):
        """The payload carries every field of a `SubmissionContractEntryResponse`."""
        payload = SubmissionContractEntryPayload.model_validate(
            entry_response(contract, allow_submissions=False)
        )
        assert payload.name == "submission3"
        assert payload.project_name == "project1"
        assert payload.title == "Test Submission"
        assert payload.description == contract.description
        assert payload.allow_submissions is False
        assert payload.contract == contract.model_dump(mode="json")

    def test_missing_contract_is_rejected(self, contract: SubmissionContract):
        """A metadata-only response, as `create` and `overview` return, is rejected."""
        response = entry_response(contract)
        del response["contract"]
        with pytest.raises(PydanticValidationError):
            SubmissionContractEntryPayload.model_validate(response)


class TestSubmission:
    def test_parses_submission_response(self):
        """A `SubmissionResponse` dict parses into typed fields."""
        submission = Submission.model_validate(submission_response())
        assert submission.uuid == UUID("8f2b7c1e-3a4d-4e5f-9a6b-7c8d9e0f1a2b")
        assert submission.submission_contract_name == "submission3"
        assert submission.project_name == "project1"
        assert submission.submitted_by == "alice"
        assert submission.original_filename == "bundle.parquet"
        assert submission.size == 1024
        assert submission.hash == "ab" * 32
        assert submission.state == "received"
        assert isinstance(submission.created_at, datetime)

    @pytest.mark.parametrize(
        "state",
        ["received", "processing", "current", "superseded", "rejected", "failed"],
    )
    def test_accepts_every_state(self, state: str):
        """Every state the server reports is accepted."""
        assert Submission.model_validate(submission_response(state)).state == state

    def test_rejects_unknown_state(self):
        """A state outside `SubmissionState` is rejected."""
        with pytest.raises(PydanticValidationError):
            Submission.model_validate(submission_response("pending"))


class TestProcessingOutcome:
    def test_failure_row_fields_follow_validation_rows(self) -> None:
        """`FailureRow` holds the fields of a `to_list()` row plus `target`, `count`."""
        schema = TableSchema.model_validate(
            {"fields": [{"name": "value", "type": "integer"}]}
        )
        with pytest.raises(SchemaValidationError) as exc_info:
            schema.validate_dataframe(pd.DataFrame({"value": ["x"]}))
        row_fields = set(exc_info.value.to_list()[0])

        assert set(FailureRow.model_fields) == row_fields | {"target", "count"}

    def test_rejected_outcome_parses_into_nested_models(self) -> None:
        """Failure rows, check summaries and unclaimed rows parse at every level."""
        response = {
            **submission_response("rejected"),
            "processing_outcome": {
                "errors": [
                    {
                        "type": "TargetValidationError",
                        "message": "Validation failed for 1 target",
                        "failures": [
                            {
                                "target": "gdp",
                                "schema_context": "Column",
                                "column": "value",
                                "check": "greater_than_or_equal_to(0)",
                                "check_description": "must be at least 0",
                                "check_number": 0,
                                "failure_case": -3.5,
                                "index": 4,
                                "count": 2,
                            }
                        ],
                        "checks": [
                            {
                                "target": "gdp",
                                "column": "value",
                                "check": "greater_than_or_equal_to(0)",
                                "check_description": "must be at least 0",
                                "affected_rows": 12,
                                "distinct_failure_cases": 5,
                                "listed_failure_cases": 1,
                            }
                        ],
                    },
                    {
                        "type": "UnclaimedRowsError",
                        "message": "7 rows are claimed by no target",
                        "unclaimed_rows": [{"country": "XX", "value": 1}],
                        "unclaimed_total": 7,
                    },
                ]
            },
        }

        outcome = Submission.model_validate(response).processing_outcome

        assert outcome is not None and outcome.errors is not None
        target_error, unclaimed_error = outcome.errors
        assert target_error.failures is not None and target_error.checks is not None
        assert target_error.failures[0].count == 2
        assert target_error.checks[0].affected_rows == 12
        assert unclaimed_error.unclaimed_total == 7

    def test_response_without_outcome_gives_none(self) -> None:
        """An upload or list response, which has no outcome, parses with `None`."""
        submission = Submission.model_validate(submission_response("current"))
        assert submission.processing_outcome is None
