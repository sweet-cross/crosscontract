import io
import re
from collections.abc import Iterator
from unittest.mock import Mock, patch

import pandas as pd
import pyarrow as pa
import pytest
from pydantic import ValidationError as PydanticValidationError

from crosscontract.contracts.submission import SubmissionContract
from crosscontract.crossclient.services import CrossContractResolver
from crosscontract.crossclient.services.submission import submission_resource
from crosscontract.crossclient.services.submission.schemas import Submission
from crosscontract.crossclient.services.submission.submission_resource import (
    SubmissionContractResource,
)
from crosscontract.crossclient.services.submission.submission_service import (
    SubmissionContractService,
)
from crosscontract.exceptions import (
    SchemaValidationError,
    TargetValidationError,
    UnclaimedRowsError,
)
from crosscontract.handlers import SubmissionHandler
from tests.conftest import bound_arguments, bundle

from .conftest import entry_response, submission_response


@pytest.fixture
def service() -> Mock:
    """A stand-in for the `SubmissionContractService` the resource delegates to."""
    return Mock()


@pytest.fixture
def resource(service: Mock, contract: SubmissionContract) -> SubmissionContractResource:
    """A resource built from the shared `SubmissionContract` fixture."""
    return SubmissionContractResource.from_response(service, entry_response(contract))


class TestFromResponse:
    def test_builds_resource(self, service: Mock, contract: SubmissionContract):
        """from_response populates every property and parses the contract."""
        resource = SubmissionContractResource.from_response(
            service, entry_response(contract, allow_submissions=False)
        )
        assert resource.name == "submission3"
        assert resource.project_name == "project1"
        assert resource.title == "Test Submission"
        assert resource.description == contract.description
        assert resource.tags == contract.tags
        assert resource.allow_submissions is False
        assert isinstance(resource.contract, SubmissionContract)
        assert resource.contract == contract

    def test_malformed_response(self, service: Mock):
        """from_response surfaces a validation error if the payload is malformed."""
        with pytest.raises(PydanticValidationError):
            SubmissionContractResource.from_response(
                service, {"name": "x", "project_name": "p"}
            )

    def test_invalid_contract(self, service: Mock, contract: SubmissionContract):
        """A `contract` that is not a valid `SubmissionContract` is rejected."""
        response = entry_response(contract)
        del response["contract"]["extraction"]
        with pytest.raises(PydanticValidationError):
            SubmissionContractResource.from_response(service, response)

    def test_representation(self, resource: SubmissionContractResource):
        """The repr names the class and the submission contract."""
        repr_str = repr(resource)
        assert "SubmissionContractResource" in repr_str
        assert "submission3" in repr_str


class TestPublicSurface:
    @pytest.mark.parametrize(
        "attribute, value",
        [
            ("name", "other"),
            ("contract", None),
            ("project_name", "other"),
            ("title", "other"),
            ("description", "other"),
            ("tags", ["other"]),
            ("allow_submissions", False),
        ],
    )
    def test_property_is_read_only(
        self, resource: SubmissionContractResource, attribute: str, value: object
    ):
        """Assigning to a property raises instead of changing local state."""
        with pytest.raises(AttributeError):
            setattr(resource, attribute, value)


class TestServiceDelegation:
    @pytest.mark.parametrize("allow", [False, True])
    def test_set_allow_submissions_updates_flag(
        self, service: Mock, contract: SubmissionContract, allow: bool
    ):
        """The service is called with the name and the value, which is then kept."""
        resource = SubmissionContractResource.from_response(
            service, entry_response(contract, allow_submissions=not allow)
        )
        resource.set_allow_submissions(allow)
        service.set_allow_submissions.assert_called_once_with("submission3", allow)
        assert resource.allow_submissions is allow

    def test_set_allow_submissions_failure_keeps_flag(
        self, service: Mock, resource: SubmissionContractResource
    ):
        """If the service raises, the local flag is left as it was."""
        service.set_allow_submissions.side_effect = RuntimeError("server said no")
        with pytest.raises(RuntimeError, match="server said no"):
            resource.set_allow_submissions(False)
        assert resource.allow_submissions is True

    def test_delete(self, service: Mock, resource: SubmissionContractResource):
        """delete() deletes the submission contract by name through the service."""
        resource.delete()
        service.delete.assert_called_once_with("submission3")

    def test_refresh_name_mismatch(
        self,
        service: Mock,
        contract: SubmissionContract,
        resource: SubmissionContractResource,
    ):
        """refresh() raises if the platform returns a different submission contract."""
        other = contract.model_copy(update={"name": "something_else"})
        service.get.return_value = SubmissionContractResource.from_response(
            service, entry_response(other)
        )

        with pytest.raises(ValueError, match="does not match resource name"):
            resource.refresh()

    def test_refresh_replaces_state(self, service: Mock, contract: SubmissionContract):
        """refresh() re-fetches by name and replaces contract, project and flag."""
        resource = SubmissionContractResource.from_response(
            service, entry_response(contract, allow_submissions=True)
        )
        updated_contract = contract.model_copy(update={"title": "New title"})
        service.get.return_value = SubmissionContractResource.from_response(
            service,
            entry_response(
                updated_contract, allow_submissions=False, project_name="project2"
            ),
        )

        resource.refresh()

        service.get.assert_called_once_with("submission3")
        assert resource.contract.title == "New title"
        assert resource.project_name == "project2"
        assert resource.allow_submissions is False

    def test_submissions(self, service: Mock, resource: SubmissionContractResource):
        """submissions() returns what the service lists for this contract."""
        submissions = [Submission.model_validate(submission_response())]
        service.list_submissions.return_value = submissions

        assert resource.submissions() == submissions
        service.list_submissions.assert_called_once_with("submission3")

    def test_get_current_submissions(
        self, service: Mock, resource: SubmissionContractResource
    ) -> None:
        """get_current_submissions() returns the service's frame for this contract."""
        frame = pd.DataFrame({"uuid": ["a"], "target": ["gdp"], "rows": [3]})
        service.get_current_submissions.return_value = frame

        assert resource.get_current_submissions() is frame
        service.get_current_submissions.assert_called_once_with("submission3")


class TestValidateSubmission:
    """The resource hands its stored contract and a client resolver to a handler."""

    @pytest.fixture
    def cross_client(self) -> Mock:
        """A stand-in for the `CrossClient` the service is built on."""
        return Mock()

    @pytest.fixture
    def service(self, cross_client: Mock) -> SubmissionContractService:
        """A real service, so the resource reaches the client as it does in use."""
        return SubmissionContractService(cross_client)

    @pytest.fixture
    def df(self) -> pd.DataFrame:
        return bundle(("a", "CH", 2020, 1.0))

    @pytest.fixture
    def handler(self):
        """Replace the handler class the resource builds."""
        with patch.object(
            submission_resource, "SubmissionHandler", autospec=True
        ) as handler:
            yield handler

    @staticmethod
    def validated(handler: Mock) -> dict:
        return bound_arguments(
            SubmissionHandler.validate_submission,
            handler.return_value.validate_submission.call_args,
        )

    def test_handler_holds_the_stored_contract_and_the_bundle(
        self, resource, df, handler
    ):
        resource.validate_submission(df)
        arguments = bound_arguments(SubmissionHandler.__init__, handler.call_args)
        assert arguments["contract"] is resource.contract
        assert arguments["bundle"] is df

    def test_resolver_reads_through_the_client_contracts(
        self, resource, cross_client, df, handler
    ):
        resource.validate_submission(df)
        resolver = self.validated(handler)["resolver"]
        assert isinstance(resolver, CrossContractResolver)
        assert resolver._service is cross_client.contracts

    def test_returns_the_handlers_result(self, resource, df, handler):
        result = resource.validate_submission(df)
        assert result is handler.return_value.validate_submission.return_value

    def test_default_flags(self, resource, df, handler):
        resource.validate_submission(df)
        arguments = self.validated(handler)
        assert arguments["check_existing_primary_key"] is False
        assert arguments["check_existing_foreign_key"] is True
        assert arguments["check_dimension_granularity"] is True
        assert arguments["lazy"] is True

    def test_explicit_flags_are_forwarded(self, resource, df, handler):
        resource.validate_submission(
            df,
            check_existing_primary_key=True,
            check_existing_foreign_key=False,
            check_dimension_granularity=False,
            lazy=False,
        )
        arguments = self.validated(handler)
        assert arguments["check_existing_primary_key"] is True
        assert arguments["check_existing_foreign_key"] is False
        assert arguments["check_dimension_granularity"] is False
        assert arguments["lazy"] is False


class TestSubmit:
    """`submit` validates through the resource, then uploads the delivered bundle."""

    @pytest.fixture
    def df(self) -> pd.DataFrame:
        return bundle(("a", "CH", 2020, 1.0))

    @pytest.fixture
    def validate(self, df):
        """Replace validation with one that passes, returning a coerced frame
        that differs from the bundle."""
        coerced = {"t_a": df.assign(year=df["year"].astype("float64"))}
        with patch.object(
            SubmissionContractResource, "validate_submission", return_value=coerced
        ) as validate:
            yield validate

    @staticmethod
    def uploaded(service: Mock) -> dict:
        return bound_arguments(
            SubmissionContractService._upload_submission,
            service._upload_submission.call_args,
        )

    def test_validates_before_uploading(self, resource, service, df, validate):
        order = []
        validate.side_effect = lambda *args, **kwargs: order.append("validate")
        service._upload_submission.side_effect = lambda *args, **kwargs: order.append(
            "upload"
        )

        resource.submit(df)

        assert order == ["validate", "upload"]

    def test_uploads_the_delivered_bundle_as_parquet(
        self, resource, service, df, validate
    ):
        """The frame as handed in is uploaded, dtypes intact, never the coerced
        one validation returns."""
        resource.submit(df)

        uploaded = self.uploaded(service)
        assert uploaded["name"] == resource.name
        file = uploaded["file"]
        content = file if isinstance(file, bytes) else file.read()
        pd.testing.assert_frame_equal(pd.read_parquet(io.BytesIO(content)), df)

    def test_returns_the_submission(self, resource, service, df, validate):
        assert resource.submit(df) is service._upload_submission.return_value

    @pytest.mark.parametrize(
        "error",
        [
            SchemaValidationError("bundle failed"),
            UnclaimedRowsError(pd.DataFrame({"variable": ["b"]})),
            TargetValidationError({}),
            ValueError("unresolvable target contract"),
        ],
        ids=["bundle", "unclaimed_rows", "targets", "references"],
    )
    def test_no_upload_when_validation_fails(
        self, resource, service, df, validate, error
    ):
        validate.side_effect = error

        with pytest.raises(type(error)):
            resource.submit(df)

        service._upload_submission.assert_not_called()

    def test_validation_runs_with_its_defaults(self, resource, df, validate):
        """`submit` passes only the bundle, so `validate_submission`'s defaults
        apply."""
        resource.submit(df)

        args, kwargs = validate.call_args
        passed = [*args, *kwargs.values()]
        assert len(passed) == 1
        assert passed[0] is df

    def test_validate_false_skips_validation_and_uploads(
        self, resource, service, df, validate
    ):
        resource.submit(df, validate=False)

        validate.assert_not_called()
        service._upload_submission.assert_called_once()

    def test_given_filename_is_the_stem_plus_parquet(
        self, resource, service, df, validate
    ):
        resource.submit(df, filename="my_bundle")

        assert self.uploaded(service)["filename"] == "my_bundle.parquet"

    def test_default_filename_is_the_name_plus_timestamp_plus_parquet(
        self, resource, service, df, validate
    ):
        """Without a filename, the upload is named after the submission contract
        and the UTC time of the upload, e.g. `submission3_20261017124301.parquet`."""
        resource.submit(df)

        filename = self.uploaded(service)["filename"]
        assert re.fullmatch(r"submission3_\d{14}\.parquet", filename)


class TestValidateSubmissionParquetCheck:
    """Validation also fails for a bundle that cannot be written as parquet."""

    @pytest.fixture
    def handler(self) -> Iterator[Mock]:
        """Replace the handler class so every schema check passes.

        Yields:
            Mock: The patched `SubmissionHandler` class.
        """
        with patch.object(
            submission_resource, "SubmissionHandler", autospec=True
        ) as handler:
            yield handler

    @pytest.fixture
    def mixed_df(self) -> pd.DataFrame:
        """A bundle whose `country` column mixes strings and integers.

        Returns:
            pd.DataFrame: Two rows.
        """
        return pd.DataFrame(
            {
                "variable": ["a", "a"],
                "country": ["CH", 5],
                "year": [2020, 2021],
                "value": [1.0, 2.0],
            }
        )

    def test_mixed_type_column_raises_arrow_error(
        self,
        resource: SubmissionContractResource,
        handler: Mock,
        mixed_df: pd.DataFrame,
    ) -> None:
        """A column mixing str and int fails validation with an Arrow error."""
        with pytest.raises((pa.ArrowTypeError, pa.ArrowInvalid)):
            resource.validate_submission(mixed_df)

    def test_valid_bundle_returns_the_targets_unchanged(
        self, resource: SubmissionContractResource, handler: Mock
    ) -> None:
        """A writable bundle still returns the handler's target dict."""
        df = bundle(("a", "CH", 2020, 1.0))

        result = resource.validate_submission(df)

        assert result is handler.return_value.validate_submission.return_value


class TestSubmitWait:
    """`submit(wait=True)` hands the uploaded Submission to the service's wait."""

    @pytest.fixture
    def df(self) -> pd.DataFrame:
        """A valid bundle.

        Returns:
            pd.DataFrame: One bundle row.
        """
        return bundle(("a", "CH", 2020, 1.0))

    @pytest.fixture
    def validate(self) -> Iterator[Mock]:
        """Patch the resource's validation to pass.

        Yields:
            Mock: The patched `validate_submission`.
        """
        with patch.object(
            SubmissionContractResource, "validate_submission", return_value={}
        ) as validate:
            yield validate

    def test_without_wait_returns_the_upload_and_never_polls(
        self,
        resource: SubmissionContractResource,
        service: Mock,
        df: pd.DataFrame,
        validate: Mock,
    ) -> None:
        """Without `wait`, the upload's result is returned; `on_poll` is not used."""
        calls: list[Submission] = []

        result = resource.submit(df, on_poll=calls.append)

        assert result is service._upload_submission.return_value
        service.wait_until_processed.assert_not_called()
        assert calls == []

    def test_wait_returns_what_wait_until_processed_returns(
        self,
        resource: SubmissionContractResource,
        service: Mock,
        df: pd.DataFrame,
        validate: Mock,
    ) -> None:
        """With `wait=True`, the processed Submission is returned, not the upload's."""
        result = resource.submit(df, wait=True)

        assert result is service.wait_until_processed.return_value
        assert result is not service._upload_submission.return_value

    def test_waits_on_the_uploaded_submission_after_the_upload(
        self,
        resource: SubmissionContractResource,
        service: Mock,
        df: pd.DataFrame,
        validate: Mock,
    ) -> None:
        """The upload is waited on afterwards, with `timeout` and `on_poll`."""
        order: list[str] = []
        service._upload_submission.side_effect = lambda *a, **k: (
            order.append("upload") or "uploaded"
        )
        service.wait_until_processed.side_effect = lambda *a, **k: order.append("wait")

        def on_poll(submission: Submission) -> None:
            """Ignore the poll."""

        resource.submit(df, wait=True, timeout=42.0, on_poll=on_poll)

        waited = bound_arguments(
            SubmissionContractService.wait_until_processed,
            service.wait_until_processed.call_args,
        )
        assert order == ["upload", "wait"]
        assert waited["submission"] == "uploaded"
        assert waited["timeout"] == 42.0
        assert waited["on_poll"] is on_poll
