import io
import json
import logging
from collections.abc import Callable, Generator, Iterator
from contextlib import contextmanager
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import default
from typing import Any
from unittest.mock import patch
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
    SubmissionTimeoutError,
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


def submission_in(state: str) -> Submission:
    """Build a `Submission` in the given state.

    Args:
        state (str): The state of the Submission.

    Returns:
        Submission: The Submission, otherwise as `submission_response` builds it.
    """
    return Submission.model_validate(submission_response(state))


class TestWaitUntilProcessed:
    @pytest.fixture
    def sleeps(self) -> Iterator[list[float]]:
        """Replace the clock with a fake one that sleeping advances.

        Yields:
            list[float]: The durations passed to `time.sleep`, in order.
        """
        now = [1000.0]
        slept: list[float] = []

        def fake_sleep(seconds: float) -> None:
            """Record the sleep and advance the fake clock.

            Args:
                seconds (float): The duration asked for.
            """
            slept.append(seconds)
            now[0] += seconds

        with (
            patch("time.sleep", side_effect=fake_sleep),
            patch("time.monotonic", side_effect=lambda: now[0]),
        ):
            yield slept

    @staticmethod
    @contextmanager
    def polls(states: list[str]) -> Generator[respx.Route, None, None]:
        """Mock the submission endpoint to return the given states in turn.

        The last state repeats; more than 200 polls fail the test.

        Args:
            states (list[str]): The states the polls return, in order.

        Yields:
            respx.Route: The mocked route, to count the polls.
        """
        calls = {"n": 0}

        def respond(request: httpx.Request) -> httpx.Response:
            """Answer one poll with the next state.

            Args:
                request (httpx.Request): The poll request.

            Returns:
                httpx.Response: The Submission in the next state.
            """
            calls["n"] += 1
            assert calls["n"] < 200, "polled without end"
            state = states[min(calls["n"], len(states)) - 1]
            return httpx.Response(200, json=submission_response(state))

        with respx.mock:
            route = respx.get(f"{SUBMISSION_URL}/{SUBMISSION_UUID}")
            route.side_effect = respond
            yield route

    @pytest.mark.parametrize("state", ["current", "rejected", "failed", "superseded"])
    def test_final_state_on_first_poll_returns_without_sleeping(
        self, service: SubmissionContractService, sleeps: list[float], state: str
    ) -> None:
        """Each final state ends the wait at once and is returned, not raised."""
        with self.polls([state]) as info:
            result = service.wait_until_processed(SUBMISSION_UUID)

        assert result.state == state
        assert info.call_count == 1
        assert sleeps == []

    def test_polls_past_non_final_states_sleeping_the_interval(
        self, service: SubmissionContractService, sleeps: list[float]
    ) -> None:
        """Non-final states are polled past, `poll_interval` apart."""
        with self.polls(["received", "processing", "current"]) as info:
            result = service.wait_until_processed(
                SUBMISSION_UUID, timeout=100, poll_interval=7.5
            )

        assert result.state == "current"
        assert info.call_count == 3
        assert sleeps == [7.5, 7.5]

    def test_on_poll_receives_every_polled_submission_final_one_included(
        self, service: SubmissionContractService, sleeps: list[float]
    ) -> None:
        """The callback gets each polled Submission, in order, the final one too."""
        seen: list[Submission] = []

        with self.polls(["received", "processing", "current"]):
            result = service.wait_until_processed(SUBMISSION_UUID, on_poll=seen.append)

        assert [submission.state for submission in seen] == [
            "received",
            "processing",
            "current",
        ]
        assert seen[-1] is result

    def test_on_poll_reports_every_poll_of_a_timed_out_wait(
        self, service: SubmissionContractService, sleeps: list[float]
    ) -> None:
        """A wait that times out has reported each of its polls."""
        seen: list[Submission] = []

        with self.polls(["received"]) as info:
            with pytest.raises(SubmissionTimeoutError):
                service.wait_until_processed(
                    SUBMISSION_UUID, timeout=10, poll_interval=3, on_poll=seen.append
                )

        assert len(seen) == info.call_count == 5

    def test_logs_each_non_final_poll_at_debug(
        self,
        service: SubmissionContractService,
        sleeps: list[float],
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Each poll that finds a non-final state logs that state at DEBUG."""
        with (
            caplog.at_level(logging.DEBUG, logger="crossclient"),
            self.polls(["received", "processing", "current"]),
        ):
            service.wait_until_processed(SUBMISSION_UUID, poll_interval=2.0)

        assert caplog.record_tuples == [
            (
                "crossclient",
                logging.DEBUG,
                f"Submission {SUBMISSION_UUID} is 'received' after 0.0 s; "
                "polling again in 2.0 s.",
            ),
            (
                "crossclient",
                logging.DEBUG,
                f"Submission {SUBMISSION_UUID} is 'processing' after 2.0 s; "
                "polling again in 2.0 s.",
            ),
        ]

    @pytest.mark.parametrize(
        "make_argument",
        [
            lambda: submission_in("received"),
            lambda: UUID(SUBMISSION_UUID),
            lambda: SUBMISSION_UUID,
        ],
        ids=["submission", "uuid", "str"],
    )
    def test_accepts_submission_uuid_or_str(
        self,
        service: SubmissionContractService,
        sleeps: list[float],
        make_argument: Callable[[], Submission | UUID | str],
    ) -> None:
        """A Submission, a UUID and a str all poll the same uuid."""
        with self.polls(["current"]) as route:
            service.wait_until_processed(make_argument())

        assert route.call_count == 1

    def test_times_out_after_timeout_naming_the_last_state(
        self, service: SubmissionContractService, sleeps: list[float]
    ) -> None:
        """Without a final state in `timeout` seconds, the error names the last."""
        with self.polls(["received", "processing"]):
            with pytest.raises(SubmissionTimeoutError) as excinfo:
                service.wait_until_processed(
                    SUBMISSION_UUID, timeout=10, poll_interval=3
                )

        assert excinfo.value.last_state == "processing"
        assert excinfo.value.uuid == SUBMISSION_UUID
        assert "processing" in str(excinfo.value)
        assert isinstance(excinfo.value, TimeoutError)
        assert sleeps == [3, 3, 3, 1]

    def test_client_error_propagates_unchanged(
        self, service: SubmissionContractService, sleeps: list[float]
    ) -> None:
        """A failing poll raises its `CrossClientError`, not wrapped or swallowed."""
        with respx.mock:
            respx.get(f"{SUBMISSION_URL}/{SUBMISSION_UUID}").side_effect = [
                httpx.Response(200, json=submission_response("processing")),
                httpx.Response(404, json={"detail": "gone"}),
            ]
            with pytest.raises(ResourceNotFoundError):
                service.wait_until_processed(SUBMISSION_UUID)


def test_client_exposes_service(auth_client: CrossClient):
    """The client exposes a `SubmissionContractService` as `submissions`."""
    assert isinstance(auth_client.submissions, SubmissionContractService)
