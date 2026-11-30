import io
import json
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import default
from typing import Any
from uuid import UUID

import httpx
import pandas as pd
import pytest
import respx

from crosscontract.contracts.submission import SubmissionContract
from crosscontract.crossclient import CrossClient
from crosscontract.crossclient.services.submission.schemas import Submission
from crosscontract.crossclient.services.submission.submission_resource import (
    SubmissionContractResource,
)
from crosscontract.crossclient.services.submission.submission_service import (
    SubmissionContractService,
)
from crosscontract.exceptions import (
    ConflictError,
    PermissionDeniedError,
    ResourceNotFoundError,
    ServerError,
)

from .conftest import entry_response, metadata_response, submission_response

API_URL = "https://api.example.com/api/v1"
SUBMISSION_URL = f"{API_URL}/submission"
CONTRACT_URL = f"{SUBMISSION_URL}/contract"
SUBMISSION_UUID = "8f2b7c1e-3a4d-4e5f-9a6b-7c8d9e0f1a2b"
OTHER_UUID = "11111111-2222-4333-8444-555555555555"
PROJECT_OVERVIEW_URL = f"{API_URL}/project/project1/submissions/overview"
GDP_TARGET: dict[str, Any] = {"target": "gdp", "data_contract": "gdp_v", "rows": 10}
POP_TARGET: dict[str, Any] = {"target": "pop", "data_contract": "pop_v", "rows": 4}


@pytest.fixture
def service(auth_client: CrossClient) -> SubmissionContractService:
    """A `SubmissionContractService` on the pre-authenticated client."""
    return SubmissionContractService(auth_client)


def page(items: list[dict]) -> dict:
    """Wrap items in the server's `Page` envelope, as returned without `limit`."""
    return {
        "items": items,
        "total": len(items),
        "skip": 0,
        "limit": None,
        "has_next": False,
    }


def overview_entry(
    uuid: str, replace_key_values: dict[str, Any], targets: list[dict[str, Any]]
) -> dict[str, Any]:
    """Build one entry of a server-style contract overview."""
    return {
        "uuid": uuid,
        "submitted_by": "alice",
        "created_at": "2026-10-16T12:00:00Z",
        "original_filename": "bundle.parquet",
        "replace_key_values": replace_key_values,
        "targets": targets,
    }


def overview_response(
    replace_key: list[str] | str,
    entries: list[dict[str, Any]],
    name: str = "submission3",
) -> dict[str, Any]:
    """Build a server-style contract overview response."""
    return {
        "submission_contract_name": name,
        "project_name": "project1",
        "replace_key": replace_key,
        "entries": entries,
    }


class TestCreate:
    @respx.mock
    def test_posts_then_gets(
        self, service: SubmissionContractService, contract: SubmissionContract
    ):
        """create() posts the contract, then reads it back by name."""
        respx.post(CONTRACT_URL).respond(201, json=metadata_response(contract))
        respx.get(f"{CONTRACT_URL}/{contract.name}").respond(
            200, json=entry_response(contract)
        )

        service.create(contract)

        assert [call.request.method for call in respx.calls] == ["POST", "GET"]
        assert json.loads(respx.calls[0].request.content)["name"] == contract.name

    @respx.mock
    def test_resource_reflects_get(
        self, service: SubmissionContractService, contract: SubmissionContract
    ):
        """The returned resource is built from the GET, not the POST response."""
        respx.post(CONTRACT_URL).respond(
            201, json=metadata_response(contract, allow_submissions=False)
        )
        respx.get(f"{CONTRACT_URL}/{contract.name}").respond(
            200, json=entry_response(contract, allow_submissions=True)
        )

        resource = service.create(contract)

        assert isinstance(resource, SubmissionContractResource)
        assert resource.name == contract.name
        assert resource.allow_submissions is True
        assert resource.contract == contract

    @respx.mock
    def test_failed_post_skips_get(
        self, service: SubmissionContractService, contract: SubmissionContract
    ):
        """A rejected POST raises and is not followed by a GET."""
        respx.post(CONTRACT_URL).respond(403, json={"detail": "Not a manager"})
        get_route = respx.get(f"{CONTRACT_URL}/{contract.name}")

        with pytest.raises(PermissionDeniedError):
            service.create(contract)

        assert not get_route.called


class TestContractEndpoints:
    @respx.mock
    def test_get(
        self, service: SubmissionContractService, contract: SubmissionContract
    ):
        """get() reads the submission contract by name into a resource."""
        respx.get(f"{CONTRACT_URL}/{contract.name}").respond(
            200, json=entry_response(contract, allow_submissions=False)
        )

        resource = service.get(contract.name)

        assert isinstance(resource, SubmissionContractResource)
        assert resource.project_name == "project1"
        assert resource.allow_submissions is False
        assert resource.contract == contract

    @respx.mock
    def test_overview(
        self, service: SubmissionContractService, contract: SubmissionContract
    ):
        """overview() lists a project's submission contracts as a DataFrame."""
        route = respx.get(CONTRACT_URL).respond(
            200, json=page([metadata_response(contract)])
        )

        df = service.overview("project1")

        params = route.calls.last.request.url.params
        assert params.get("project_name") == "project1"
        assert "limit" not in params
        assert isinstance(df, pd.DataFrame)
        assert list(df.columns) == list(metadata_response(contract))
        assert df["name"].tolist() == [contract.name]

    @respx.mock
    def test_delete(self, service: SubmissionContractService):
        """delete() deletes the submission contract by name."""
        route = respx.delete(f"{CONTRACT_URL}/submission3").respond(204)

        assert service.delete("submission3") is None
        assert route.called

    @pytest.mark.parametrize("allow", [False, True])
    @respx.mock
    def test_set_allow_submissions(
        self,
        service: SubmissionContractService,
        contract: SubmissionContract,
        allow: bool,
    ):
        """set_allow_submissions() sends exactly the flag to set."""
        route = respx.put(f"{CONTRACT_URL}/{contract.name}/allow-submissions").respond(
            200, json=metadata_response(contract, allow_submissions=allow)
        )

        assert service.set_allow_submissions(contract.name, allow) is None
        assert json.loads(route.calls.last.request.content) == {
            "allow_submissions": allow
        }


class TestSubmissionEndpoints:
    @respx.mock
    def test_get_submission_info(self, service: SubmissionContractService) -> None:
        """get_submission_info() reads one submission by uuid, with its outcome."""
        respx.get(f"{SUBMISSION_URL}/{SUBMISSION_UUID}").respond(
            200,
            json={
                **submission_response("current"),
                "processing_outcome": {
                    "row_counts": {"gdp": 10},
                    "replace_key_values": {"region": "CH"},
                    "replaces": OTHER_UUID,
                },
            },
        )

        submission = service.get_submission_info(SUBMISSION_UUID)

        assert isinstance(submission, Submission)
        assert str(submission.uuid) == SUBMISSION_UUID
        assert submission.state == "current"
        assert submission.processing_outcome is not None
        assert submission.processing_outcome.row_counts == {"gdp": 10}
        assert submission.processing_outcome.replace_key_values == {"region": "CH"}
        assert submission.processing_outcome.replaces == UUID(OTHER_UUID)

    @respx.mock
    def test_list_submissions(self, service: SubmissionContractService):
        """list_submissions() returns every submission of a submission contract."""
        route = respx.get(f"{CONTRACT_URL}/submission3/data").respond(
            200,
            json=page(
                [submission_response("superseded"), submission_response("current")]
            ),
        )

        submissions = service.list_submissions("submission3")

        assert "limit" not in route.calls.last.request.url.params
        assert all(isinstance(s, Submission) for s in submissions)
        assert [s.state for s in submissions] == ["superseded", "current"]

    @respx.mock
    def test_list_submissions_empty(self, service: SubmissionContractService):
        """A submission contract without submissions gives an empty list."""
        respx.get(f"{CONTRACT_URL}/submission3/data").respond(200, json=page([]))

        assert service.list_submissions("submission3") == []


def uploaded_parts(request: httpx.Request) -> list[EmailMessage]:
    """Split a multipart request body into its parts.

    Args:
        request (httpx.Request): The recorded request.

    Returns:
        list[EmailMessage]: One message per multipart part.
    """
    header = b"Content-Type: " + request.headers["content-type"].encode()
    message = BytesParser(policy=default).parsebytes(
        header + b"\r\n\r\n" + request.content
    )
    return list(message.iter_parts())


class TestUploadSubmission:
    @pytest.mark.parametrize(
        "file",
        [b"PAR1 bundle bytes", io.BytesIO(b"PAR1 bundle bytes")],
        ids=["bytes", "binary_io"],
    )
    @respx.mock
    def test_posts_the_file_unchanged(self, service: SubmissionContractService, file):
        """_upload_submission() posts one file part carrying the given name and
        bytes."""
        route = respx.post(f"{CONTRACT_URL}/submission3/data").respond(
            201, json=submission_response()
        )

        service._upload_submission("submission3", file, "bundle.parquet")

        (part,) = uploaded_parts(route.calls.last.request)
        assert part.get_filename() == "bundle.parquet"
        assert part.get_payload(decode=True) == b"PAR1 bundle bytes"

    @respx.mock
    def test_returns_the_received_submission(self, service: SubmissionContractService):
        respx.post(f"{CONTRACT_URL}/submission3/data").respond(
            201, json=submission_response("received")
        )

        submission = service._upload_submission(
            "submission3", b"PAR1", "bundle.parquet"
        )

        assert isinstance(submission, Submission)
        assert submission.state == "received"

    @pytest.mark.parametrize(
        "status, error",
        [
            (404, ResourceNotFoundError),
            (403, PermissionDeniedError),
            (409, ConflictError),
        ],
    )
    @respx.mock
    def test_failed_upload_raises_mapped_error(
        self, service: SubmissionContractService, status: int, error: type
    ):
        """A rejected upload, e.g. an unsupported file extension, raises the
        mapped exception."""
        respx.post(f"{CONTRACT_URL}/submission3/data").respond(
            status, json={"detail": "nope"}
        )

        with pytest.raises(error):
            service._upload_submission("submission3", b"PAR1", "bundle.parquet")


class TestErrors:
    @pytest.mark.parametrize(
        "status, error",
        [(404, ResourceNotFoundError), (403, PermissionDeniedError)],
    )
    @respx.mock
    def test_get_raises_mapped_error(
        self, service: SubmissionContractService, status: int, error: type
    ):
        """A failed read of a submission contract raises the mapped exception."""
        respx.get(f"{CONTRACT_URL}/missing").respond(status, json={"detail": "nope"})

        with pytest.raises(error):
            service.get("missing")

    @pytest.mark.parametrize(
        "status, error",
        [(404, ResourceNotFoundError), (403, PermissionDeniedError)],
    )
    @respx.mock
    def test_get_submission_info_raises_mapped_error(
        self, service: SubmissionContractService, status: int, error: type
    ) -> None:
        """A failed read of a submission raises the mapped exception."""
        respx.get(f"{SUBMISSION_URL}/{SUBMISSION_UUID}").respond(
            status, json={"detail": "nope"}
        )

        with pytest.raises(error):
            service.get_submission_info(SUBMISSION_UUID)


class TestGetSubmissionFile:
    @respx.mock
    def test_returns_the_body_unchanged(
        self, service: SubmissionContractService
    ) -> None:
        """get_submission_file() returns the response body byte for byte."""
        body = b"PAR1\x00\xff\xfe binary \r\n bytes"
        respx.get(f"{SUBMISSION_URL}/{SUBMISSION_UUID}/data").respond(200, content=body)

        assert service.get_submission_file(SUBMISSION_UUID) == body

    @pytest.mark.parametrize(
        "status, error",
        [
            (404, ResourceNotFoundError),
            (403, PermissionDeniedError),
            (500, ServerError),
        ],
    )
    @respx.mock
    def test_failed_download_raises_mapped_error(
        self, service: SubmissionContractService, status: int, error: type
    ) -> None:
        """A failed download raises the mapped exception."""
        respx.get(f"{SUBMISSION_URL}/{SUBMISSION_UUID}/data").respond(
            status, json={"detail": "nope"}
        )

        with pytest.raises(error):
            service.get_submission_file(SUBMISSION_UUID)


class TestDeleteSubmission:
    @respx.mock
    def test_deletes_without_delete_current_by_default(
        self, service: SubmissionContractService
    ) -> None:
        """delete_submission() sends DELETE with no delete_current parameter."""
        route = respx.delete(f"{SUBMISSION_URL}/{SUBMISSION_UUID}").respond(204)

        assert service.delete_submission(SUBMISSION_UUID) is None
        assert route.called
        assert "delete_current" not in route.calls.last.request.url.params

    @respx.mock
    def test_delete_current_sends_the_parameter(
        self, service: SubmissionContractService
    ) -> None:
        """delete_current=True sends delete_current=true."""
        route = respx.delete(f"{SUBMISSION_URL}/{SUBMISSION_UUID}").respond(204)

        service.delete_submission(SUBMISSION_UUID, delete_current=True)

        assert route.calls.last.request.url.params.get("delete_current") == "true"

    @pytest.mark.parametrize(
        "status, error",
        [
            (409, ConflictError),
            (403, PermissionDeniedError),
            (404, ResourceNotFoundError),
        ],
    )
    @respx.mock
    def test_failed_delete_raises_mapped_error(
        self, service: SubmissionContractService, status: int, error: type
    ) -> None:
        """A rejected delete raises the mapped exception."""
        respx.delete(f"{SUBMISSION_URL}/{SUBMISSION_UUID}").respond(
            status, json={"detail": "nope"}
        )

        with pytest.raises(error):
            service.delete_submission(SUBMISSION_UUID)


class TestGetCurrentSubmissions:
    @respx.mock
    def test_one_row_per_submission_and_target(
        self, service: SubmissionContractService
    ) -> None:
        """One row per Submission and target, replace-key columns in between."""
        respx.get(f"{CONTRACT_URL}/submission3/overview").respond(
            200,
            json=overview_response(
                ["region", "year"],
                [
                    overview_entry(
                        SUBMISSION_UUID,
                        {"region": "CH", "year": 2025},
                        [GDP_TARGET, POP_TARGET],
                    ),
                    {
                        "uuid": OTHER_UUID,
                        "submitted_by": "bob",
                        "created_at": "2026-10-17T08:30:00Z",
                        "original_filename": "other.csv",
                        "replace_key_values": {"region": "DE", "year": 2024},
                        "targets": [{**GDP_TARGET, "rows": 7}],
                    },
                ],
            ),
        )

        df = service.get_current_submissions("submission3")

        expected = pd.DataFrame(
            {
                "uuid": [SUBMISSION_UUID, SUBMISSION_UUID, OTHER_UUID],
                "submitted_by": ["alice", "alice", "bob"],
                "created_at": [
                    "2026-10-16T12:00:00Z",
                    "2026-10-16T12:00:00Z",
                    "2026-10-17T08:30:00Z",
                ],
                "original_filename": ["bundle.parquet", "bundle.parquet", "other.csv"],
                "region": ["CH", "CH", "DE"],
                "year": [2025, 2025, 2024],
                "target": ["gdp", "pop", "gdp"],
                "data_contract": ["gdp_v", "pop_v", "gdp_v"],
                "rows": [10, 4, 7],
            }
        )
        pd.testing.assert_frame_equal(df, expected)

    @respx.mock
    def test_replace_key_all_has_no_replace_key_columns(
        self, service: SubmissionContractService
    ) -> None:
        """With `replace_key: "all"` there are no replace-key columns."""
        respx.get(f"{CONTRACT_URL}/submission3/overview").respond(
            200,
            json=overview_response(
                "all", [overview_entry(SUBMISSION_UUID, {}, [GDP_TARGET, POP_TARGET])]
            ),
        )

        df = service.get_current_submissions("submission3")

        assert list(df.columns) == [
            "uuid",
            "submitted_by",
            "created_at",
            "original_filename",
            "target",
            "data_contract",
            "rows",
        ]
        assert df["target"].tolist() == ["gdp", "pop"]

    @respx.mock
    def test_no_current_submissions_gives_empty_frame(
        self, service: SubmissionContractService
    ) -> None:
        """A contract without current Submissions gives an empty DataFrame."""
        respx.get(f"{CONTRACT_URL}/submission3/overview").respond(
            200, json=overview_response(["region"], [])
        )

        df = service.get_current_submissions("submission3")

        assert isinstance(df, pd.DataFrame)
        assert df.empty

    @respx.mock
    def test_missing_contract_raises_not_found(
        self, service: SubmissionContractService
    ) -> None:
        """A 404 raises `ResourceNotFoundError`."""
        respx.get(f"{CONTRACT_URL}/missing/overview").respond(
            404, json={"detail": "nope"}
        )

        with pytest.raises(ResourceNotFoundError):
            service.get_current_submissions("missing")


class TestGetProjectCurrentSubmissions:
    @respx.mock
    def test_combines_contracts_with_name_first_and_nan_for_missing_keys(
        self, service: SubmissionContractService
    ) -> None:
        """Rows of all contracts, contract name first, `NaN` for absent key fields."""
        route = respx.get(PROJECT_OVERVIEW_URL).respond(
            200,
            json=[
                overview_response(
                    ["region"],
                    [
                        overview_entry(
                            SUBMISSION_UUID, {"region": "CH"}, [GDP_TARGET, POP_TARGET]
                        )
                    ],
                    name="alpha",
                ),
                overview_response(
                    ["quarter"],
                    [overview_entry(OTHER_UUID, {"quarter": "Q1"}, [GDP_TARGET])],
                    name="beta",
                ),
            ],
        )

        df = service.get_project_current_submissions("project1")

        assert route.called
        expected = pd.DataFrame(
            {
                "submission_contract_name": ["alpha", "alpha", "beta"],
                "uuid": [SUBMISSION_UUID, SUBMISSION_UUID, OTHER_UUID],
                "submitted_by": ["alice"] * 3,
                "created_at": ["2026-10-16T12:00:00Z"] * 3,
                "original_filename": ["bundle.parquet"] * 3,
                "region": ["CH", "CH", float("nan")],
                "target": ["gdp", "pop", "gdp"],
                "data_contract": ["gdp_v", "pop_v", "gdp_v"],
                "rows": [10, 4, 10],
                "quarter": [float("nan"), float("nan"), "Q1"],
            }
        )
        pd.testing.assert_frame_equal(df, expected)

    @respx.mock
    def test_contract_without_current_submissions_contributes_no_rows(
        self, service: SubmissionContractService
    ) -> None:
        """A contract with no entries adds no rows."""
        respx.get(PROJECT_OVERVIEW_URL).respond(
            200,
            json=[
                overview_response(["region"], [], name="alpha"),
                overview_response(
                    "all",
                    [overview_entry(SUBMISSION_UUID, {}, [GDP_TARGET])],
                    name="beta",
                ),
            ],
        )

        df = service.get_project_current_submissions("project1")

        assert df["submission_contract_name"].tolist() == ["beta"]
        assert "region" not in df.columns

    @respx.mock
    def test_project_without_contracts_gives_empty_frame(
        self, service: SubmissionContractService
    ) -> None:
        """An empty response gives an empty DataFrame."""
        respx.get(PROJECT_OVERVIEW_URL).respond(200, json=[])

        df = service.get_project_current_submissions("project1")

        assert isinstance(df, pd.DataFrame)
        assert df.empty

    @respx.mock
    def test_missing_project_raises_not_found(
        self, service: SubmissionContractService
    ) -> None:
        """A 404 raises `ResourceNotFoundError`."""
        respx.get(PROJECT_OVERVIEW_URL).respond(404, json={"detail": "nope"})

        with pytest.raises(ResourceNotFoundError):
            service.get_project_current_submissions("project1")


def test_client_exposes_service(auth_client: CrossClient):
    """The client exposes a `SubmissionContractService` as `submissions`."""
    assert isinstance(auth_client.submissions, SubmissionContractService)
