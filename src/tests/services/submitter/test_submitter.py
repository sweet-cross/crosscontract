import inspect
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, create_autospec, patch

import pandas as pd
import pytest

from crosscontract import CrossClient, CrossSubmitter
from crosscontract.crossclient import Submission
from crosscontract.crossclient.services import (
    SubmissionContractResource,
    SubmissionContractService,
)
from crosscontract.exceptions import FileReadError, SubmissionTimeoutError
from tests.conftest import bound_arguments, bundle
from tests.crossclient.submission.conftest import submission_response

USERNAME = "testuser"
PASSWORD = "secretpassword"

# Taken before any test patches it, so its signature is the real one.
WAIT_UNTIL_PROCESSED = SubmissionContractService.wait_until_processed
RESOURCE_SUBMIT = SubmissionContractResource.submit
SUBMITTER_SUBMIT = CrossSubmitter.submit
VALIDATE_SUBMISSION = CrossSubmitter.validate_submission


@pytest.fixture
def client() -> CrossClient:
    """A client whose construction does not reach the platform."""
    with patch("crosscontract.crossclient.crossclient.CrossClient.authenticate"):
        return CrossClient(USERNAME, PASSWORD)


class TestConstruction:
    def test_credentials_build_a_client(self):
        with patch("crosscontract.crossclient.crossclient.CrossClient.authenticate"):
            submitter = CrossSubmitter(username=USERNAME, password=PASSWORD)
        assert isinstance(submitter._client, CrossClient)

    def test_given_client_is_used_as_is(self, client):
        submitter = CrossSubmitter(client=client)
        assert submitter._client is client

    def test_client_wins_over_credentials(self, client):
        """No second client is built when one is handed in."""
        submitter = CrossSubmitter(username="other", password="other", client=client)
        assert submitter._client is client

    @pytest.mark.parametrize(
        "kwargs",
        [{}, {"username": USERNAME}, {"password": PASSWORD}],
        ids=["nothing", "username_only", "password_only"],
    )
    def test_incomplete_credentials_raise(self, kwargs):
        with pytest.raises(ValueError):
            CrossSubmitter(**kwargs)

    def test_resolver_is_not_a_constructor_parameter(self, client):
        with pytest.raises(TypeError):
            CrossSubmitter(client=client, resolver=object())


class TestPublicSurface:
    def test_exported_from_both_paths(self):
        """The module-level import already covers the top-level path."""
        from crosscontract.services.submitter import CrossSubmitter as FromSubmitter

        assert FromSubmitter is CrossSubmitter

    def test_listed_in_all(self):
        import crosscontract
        import crosscontract.services.submitter

        assert "CrossSubmitter" in crosscontract.__all__
        assert "CrossSubmitter" in crosscontract.services.submitter.__all__


class TestSubmit:
    """The submitter fetches the submission contract by name and passes through."""

    @pytest.fixture
    def resource(self):
        return create_autospec(SubmissionContractResource, instance=True)

    @pytest.fixture
    def get(self, resource):
        with patch.object(
            SubmissionContractService, "get", return_value=resource
        ) as get:
            yield get

    def test_fetches_by_name_and_returns_the_submission(self, client, resource, get):
        df = bundle(("a", "CH", 2020, 1.0))

        result = CrossSubmitter(client=client).submit("submission3", df)

        get.assert_called_once_with("submission3")
        arguments = bound_arguments(
            SubmissionContractResource.submit, resource.submit.call_args
        )
        assert arguments["df"] is df
        assert result is resource.submit.return_value

    def test_defaults_are_forwarded(self, client, resource, get):
        df = bundle(("a", "CH", 2020, 1.0))
        CrossSubmitter(client=client).submit("submission3", df)

        arguments = bound_arguments(
            SubmissionContractResource.submit, resource.submit.call_args
        )
        assert arguments["filename"] is None
        assert arguments["validate"] is True

    def test_filename_and_validate_are_forwarded(self, client, resource, get):
        df = bundle(("a", "CH", 2020, 1.0))
        CrossSubmitter(client=client).submit(
            "submission3", df, filename="my_bundle", validate=False
        )

        arguments = bound_arguments(
            SubmissionContractResource.submit, resource.submit.call_args
        )
        assert arguments["filename"] == "my_bundle"
        assert arguments["validate"] is False


class TestWaitUntilProcessed:
    """The submitter passes through to the submission service."""

    @pytest.fixture
    def wait(self) -> Iterator[MagicMock]:
        """Patch the service's `wait_until_processed`.

        Yields:
            MagicMock: The patched method.
        """
        with patch.object(SubmissionContractService, "wait_until_processed") as wait:
            yield wait

    def test_passes_arguments_through_and_returns_the_result(
        self, client: CrossClient, wait: MagicMock
    ) -> None:
        """The arguments reach the service and its result is returned."""
        uuid = "8f2b7c1e-3a4d-4e5f-9a6b-7c8d9e0f1a2b"

        result = CrossSubmitter(client=client).wait_until_processed(
            uuid, timeout=12.0, poll_interval=0.5
        )

        arguments = bound_arguments(WAIT_UNTIL_PROCESSED, wait.call_args)
        assert arguments["submission"] == uuid
        assert arguments["timeout"] == 12.0
        assert arguments["poll_interval"] == 0.5
        assert result is wait.return_value


class TestDefaults:
    @pytest.mark.parametrize(
        ("method", "parameter"),
        [
            (CrossSubmitter.wait_until_processed, "timeout"),
            (CrossSubmitter.wait_until_processed, "poll_interval"),
            (CrossSubmitter.submit, "timeout"),
            (CrossSubmitter.submit_file, "timeout"),
            (RESOURCE_SUBMIT, "timeout"),
        ],
        ids=[
            "wait_until_processed-timeout",
            "wait_until_processed-poll_interval",
            "submit-timeout",
            "submit_file-timeout",
            "resource_submit-timeout",
        ],
    )
    def test_wait_defaults_match_the_service(
        self, method: Callable, parameter: str
    ) -> None:
        """Every entry point that waits uses the service's defaults."""
        assert (
            inspect.signature(method).parameters[parameter].default
            == inspect.signature(WAIT_UNTIL_PROCESSED).parameters[parameter].default
        )


def submission_in(state: str) -> Submission:
    """Build a `Submission` in the given state."""
    return Submission.model_validate(submission_response(state))


def on_poll_of(method: Any, args: tuple, kwargs: dict) -> Any:
    """Pick the `on_poll` argument out of a call to `method`, `None` if absent.

    Args:
        method (Any): The plain function from the class, with `self`.
        args (tuple): The positional arguments the call received, without `self`.
        kwargs (dict): The keyword arguments the call received.

    Returns:
        Any: The `on_poll` argument, `None` if it was not passed.
    """
    bound = inspect.signature(method).bind(None, *args, **kwargs)
    return bound.arguments.get("on_poll")


def printed_states(output: str) -> list[list[str]]:
    """Group the states printed in `output` by the line they ended up on.

    A carriage return rewrites the line, so the tokens between carriage returns
    belong to one line; a newline starts the next one.

    Args:
        output (str): The captured stdout.

    Returns:
        list[list[str]]: Per line, the state words of its rewrites, in order.
    """
    lines = []
    for line in output.split("\n"):
        states = [part.split()[0] for part in line.split("\r") if part.strip()]
        if states:
            lines.append(states)
    return lines


@pytest.fixture
def clock() -> Iterator[list[float]]:
    """Replace the clock with a fake one that stands still until advanced.

    Yields:
        list[float]: A one-element list holding the current fake time in
            seconds; add to its element to let time pass.
    """
    now = [1000.0]
    with (
        patch("time.monotonic", side_effect=lambda: now[0]),
        patch("time.perf_counter", side_effect=lambda: now[0]),
        patch("time.time", side_effect=lambda: now[0]),
    ):
        yield now


def polling(
    clock: list[float],
    steps: list[tuple[float, str]],
    method: Any = RESOURCE_SUBMIT,
    error: Exception | None = None,
) -> Any:
    """Build a `side_effect` that reports the given polls to `on_poll`.

    Args:
        clock (list[float]): The fake clock to advance before each poll.
        steps (list[tuple[float, str]]): Per poll, the seconds that passed since
            the last one and the state it found.
        method (Any, optional): The real method the mock replaces, to find
            `on_poll` in the call. Defaults to the resource's `submit`.
        error (Exception | None, optional): Raised after the last poll.
            Defaults to `None`.

    Returns:
        Any: A function to use as a mock's `side_effect`; it returns the last
            polled `Submission`.
    """

    def side_effect(*args: Any, **kwargs: Any) -> Submission | None:
        """Report each poll to the call's `on_poll`, then return or raise.

        Args:
            *args (Any): The positional arguments of the mocked call.
            **kwargs (Any): The keyword arguments of the mocked call.

        Returns:
            Submission | None: The last polled Submission.
        """
        on_poll = on_poll_of(method, args, kwargs)
        last = None
        for seconds, state in steps:
            clock[0] += seconds
            last = submission_in(state)
            if on_poll is not None:
                on_poll(last)
        if error is not None:
            raise error
        return last

    return side_effect


class TestSubmitWait:
    """`wait`, `timeout` and `verbose` reach the resource's `submit`."""

    @pytest.fixture
    def resource(self) -> MagicMock:
        """A stand-in for the fetched submission contract resource.

        Returns:
            MagicMock: An autospec of `SubmissionContractResource`.
        """
        return create_autospec(SubmissionContractResource, instance=True)

    @pytest.fixture
    def get(self, resource: MagicMock) -> Iterator[MagicMock]:
        """Patch the service's `get` to return `resource`.

        Yields:
            MagicMock: The patched `get`.
        """
        with patch.object(
            SubmissionContractService, "get", return_value=resource
        ) as get:
            yield get

    def test_wait_and_timeout_are_forwarded(
        self,
        client: CrossClient,
        resource: MagicMock,
        get: MagicMock,
    ) -> None:
        """An explicit `wait` and `timeout` reach the resource."""
        CrossSubmitter(client=client).submit(
            "submission3", bundle(("a", "CH", 2020, 1.0)), wait=True, timeout=42.0
        )

        arguments = bound_arguments(RESOURCE_SUBMIT, resource.submit.call_args)
        assert arguments["wait"] is True
        assert arguments["timeout"] == 42.0


class TestVerboseProgress:
    """With `verbose=True`, the polls are printed in place, one line per state."""

    @pytest.fixture
    def resource(self) -> MagicMock:
        """A stand-in for the fetched submission contract resource.

        Returns:
            MagicMock: An autospec of `SubmissionContractResource`.
        """
        return create_autospec(SubmissionContractResource, instance=True)

    @pytest.fixture
    def get(self, resource: MagicMock) -> Iterator[MagicMock]:
        """Patch the service's `get` to return `resource`.

        Yields:
            MagicMock: The patched `get`.
        """
        with patch.object(
            SubmissionContractService, "get", return_value=resource
        ) as get:
            yield get

    @pytest.fixture
    def wait(self) -> Iterator[MagicMock]:
        """Patch the service's `wait_until_processed`.

        Yields:
            MagicMock: The patched method.
        """
        with patch.object(SubmissionContractService, "wait_until_processed") as wait:
            yield wait

    @pytest.fixture
    def df(self) -> pd.DataFrame:
        """A valid bundle.

        Returns:
            pd.DataFrame: One bundle row.
        """
        return bundle(("a", "CH", 2020, 1.0))

    STEPS = [(0, "received"), (5, "received"), (5, "processing"), (5, "current")]

    def test_submit_rewrites_the_line_per_state_and_ends_with_a_newline(
        self,
        client: CrossClient,
        resource: MagicMock,
        get: MagicMock,
        df: pd.DataFrame,
        clock: list[float],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """Rewrites share a line, a state change starts a new one, the end a newline."""
        resource.submit.side_effect = polling(clock, self.STEPS)

        CrossSubmitter(client=client).submit("submission3", df, wait=True, verbose=True)

        output = capsys.readouterr().out
        assert printed_states(output) == [
            ["received", "received"],
            ["processing"],
            ["current"],
        ]
        assert output.endswith("\n")

    def test_line_shows_the_time_spent_in_the_state(
        self,
        client: CrossClient,
        wait: MagicMock,
        clock: list[float],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """A poll 102 s after the first one in the same state reads `1 min 42 s`."""
        wait.side_effect = polling(
            clock, [(0, "received"), (102, "received")], WAIT_UNTIL_PROCESSED
        )

        CrossSubmitter(client=client).wait_until_processed(
            "8f2b7c1e-3a4d-4e5f-9a6b-7c8d9e0f1a2b", verbose=True
        )

        assert "1 min 42 s" in capsys.readouterr().out

    def test_nothing_is_printed_by_default(
        self,
        client: CrossClient,
        resource: MagicMock,
        get: MagicMock,
        wait: MagicMock,
        df: pd.DataFrame,
        clock: list[float],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """Without `verbose`, neither `submit` nor `wait_until_processed` prints."""
        resource.submit.side_effect = polling(clock, self.STEPS)
        wait.side_effect = polling(clock, self.STEPS, WAIT_UNTIL_PROCESSED)
        submitter = CrossSubmitter(client=client)

        submitter.submit("submission3", df, wait=True)
        submitter.wait_until_processed("8f2b7c1e-3a4d-4e5f-9a6b-7c8d9e0f1a2b")

        assert capsys.readouterr().out == ""

    def test_verbose_without_wait_prints_nothing(
        self,
        client: CrossClient,
        resource: MagicMock,
        get: MagicMock,
        df: pd.DataFrame,
        clock: list[float],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """`verbose=True` alone does not print, whatever the resource reports."""
        resource.submit.side_effect = polling(clock, self.STEPS)

        CrossSubmitter(client=client).submit("submission3", df, verbose=True)

        assert capsys.readouterr().out == ""

    def test_timeout_ends_the_line_before_the_error_propagates(
        self,
        client: CrossClient,
        resource: MagicMock,
        get: MagicMock,
        df: pd.DataFrame,
        clock: list[float],
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """The in-place line is ended so a traceback starts on its own line."""
        error = SubmissionTimeoutError(
            "too slow",
            uuid="8f2b7c1e-3a4d-4e5f-9a6b-7c8d9e0f1a2b",
            last_state="received",
        )
        resource.submit.side_effect = polling(
            clock, [(0, "received"), (5, "received")], error=error
        )
        # `submit` reports its polls through the resource's `on_poll`.

        with pytest.raises(SubmissionTimeoutError) as excinfo:
            CrossSubmitter(client=client).submit(
                "submission3", df, wait=True, verbose=True
            )

        assert excinfo.value is error
        output = capsys.readouterr().out
        assert printed_states(output) == [["received", "received"]]
        assert output.endswith("\n")


class TestSubmitFileWait:
    """`submit_file` hands `wait`, `timeout` and `verbose` on to `submit`."""

    @pytest.fixture
    def submit(self) -> Iterator[MagicMock]:
        """Patch the submitter's `submit`.

        Yields:
            MagicMock: The patched method.
        """
        with patch.object(CrossSubmitter, "submit") as submit:
            yield submit

    def test_wait_timeout_and_verbose_are_forwarded(
        self,
        client: CrossClient,
        submit: MagicMock,
        tmp_path: Path,
    ) -> None:
        """Explicit `wait`, `timeout` and `verbose` reach `submit`."""
        path = tmp_path / "bundle.csv"
        path.write_bytes(b"country,value\nNA,1.5")

        result = CrossSubmitter(client=client).submit_file(
            "submission3", path, wait=True, timeout=42.0, verbose=True
        )

        arguments = bound_arguments(SUBMITTER_SUBMIT, submit.call_args)
        assert arguments["wait"] is True
        assert arguments["timeout"] == 42.0
        assert arguments["verbose"] is True
        assert result is submit.return_value


class TestSubmitFile:
    """The file is read by its extension, then handed to `submit`."""

    @pytest.fixture
    def resource(self):
        return create_autospec(SubmissionContractResource, instance=True)

    @pytest.fixture
    def get(self, resource):
        with patch.object(
            SubmissionContractService, "get", return_value=resource
        ) as get:
            yield get

    @pytest.fixture
    def submit(self):
        with patch.object(CrossSubmitter, "submit") as submit:
            yield submit

    @pytest.mark.parametrize(
        ("filename", "reader"),
        [
            ("bundle.csv", "read_csv_file"),
            ("bundle.CSV", "read_csv_file"),
            ("bundle.parquet", "read_parquet_file"),
            ("bundle.Parquet", "read_parquet_file"),
        ],
    )
    def test_reader_frame_is_submitted(self, client, get, submit, filename, reader):
        df = bundle(("a", "CH", 2020, 1.0))
        with patch(f"crosscontract.services.submitter.submitter.{reader}") as read:
            read.return_value = df
            result = CrossSubmitter(client=client).submit_file(
                "submission3", Path(filename), filename="stem", validate=False
            )

        read.assert_called_once_with(Path(filename))
        submit.assert_called_once()
        arguments = bound_arguments(SUBMITTER_SUBMIT, submit.call_args)
        assert arguments["name"] == "submission3"
        assert arguments["df"] is df
        assert arguments["filename"] == "stem"
        assert arguments["validate"] is False
        assert result is submit.return_value
        get.assert_not_called()

    @pytest.mark.parametrize("extension", [".xls", ".xlsx", ".xlsm", ".ods", ".XLSX"])
    def test_excel_is_read_with_the_fetched_contract(
        self, client, resource, get, submit, extension
    ):
        df = bundle(("a", "CH", 2020, 1.0))
        with patch(
            "crosscontract.services.submitter.submitter.read_excel_bundle",
            return_value=df,
        ) as read:
            CrossSubmitter(client=client).submit_file("submission3", f"b{extension}")

        get.assert_called_once_with("submission3")
        read.assert_called_once_with(resource.contract, Path(f"b{extension}"))
        submit.assert_called_once()
        arguments = bound_arguments(SUBMITTER_SUBMIT, submit.call_args)
        assert arguments["name"] == "submission3"
        assert arguments["df"] is df
        assert arguments["filename"] is None
        assert arguments["validate"] is True

    @pytest.mark.parametrize("path", ["bundle.txt", "bundle", "bundle.csv.zip"])
    def test_unsupported_extension_raises_before_anything_is_fetched(
        self, client, get, submit, path
    ):
        with pytest.raises(ValueError, match=r"\.csv.*\.parquet.*\.xlsx"):
            CrossSubmitter(client=client).submit_file("submission3", path)

        get.assert_not_called()
        submit.assert_not_called()

    def test_read_failure_uploads_nothing(self, client, get, submit):
        with patch(
            "crosscontract.services.submitter.submitter.read_csv_file",
            side_effect=FileReadError("bad"),
        ):
            with pytest.raises(FileReadError):
                CrossSubmitter(client=client).submit_file("submission3", "bundle.csv")

        submit.assert_not_called()

    def test_csv_file_on_disk_is_submitted(self, client, get, submit, tmp_path):
        path = tmp_path / "bundle.csv"
        path.write_bytes(b"country,value\nNA,1.5")

        CrossSubmitter(client=client).submit_file("submission3", path)

        df = submit.call_args.args[1]
        assert df.loc[0, "country"] == "NA"
        assert df.loc[0, "value"] == 1.5

    def test_excel_file_on_disk_without_excel_processor_is_submitted(
        self, client, resource, get, submit, contract, tmp_path
    ):
        resource.contract = contract.model_copy(update={"excel_processor": None})
        path = tmp_path / "bundle.xlsx"
        bundle(("a", "NA", 2020, 1.5)).to_excel(path, index=False)

        CrossSubmitter(client=client).submit_file("submission3", path)

        df = submit.call_args.args[1]
        assert df.loc[0, "country"] == "NA"
        assert df.loc[0, "value"] == 1.5


class TestValidateSubmission:
    """The submitter fetches the submission contract by name and passes through."""

    @pytest.fixture
    def resource(self):
        return create_autospec(SubmissionContractResource, instance=True)

    @pytest.fixture
    def get(self, resource):
        with patch.object(
            SubmissionContractService, "get", return_value=resource
        ) as get:
            yield get

    def test_fetches_by_name_and_delegates_with_defaults(self, client, resource, get):
        df = bundle(("a", "CH", 2020, 1.0))
        result = CrossSubmitter(client=client).validate_submission("submission3", df)
        get.assert_called_once_with("submission3")
        resource.validate_submission.assert_called_once_with(
            df,
            check_existing_primary_key=False,
            check_existing_foreign_key=True,
            check_dimension_granularity=True,
            lazy=True,
        )
        assert result is resource.validate_submission.return_value

    def test_explicit_flags_are_forwarded(self, client, resource, get):
        df = bundle(("a", "CH", 2020, 1.0))
        CrossSubmitter(client=client).validate_submission(
            "submission3",
            df,
            check_existing_primary_key=True,
            check_existing_foreign_key=False,
            check_dimension_granularity=False,
            lazy=False,
        )
        resource.validate_submission.assert_called_once_with(
            df,
            check_existing_primary_key=True,
            check_existing_foreign_key=False,
            check_dimension_granularity=False,
            lazy=False,
        )


class TestValidateSubmissionFile:
    """The file is read as `submit_file` reads it, then validated, never uploaded."""

    @pytest.fixture
    def validate(self) -> Iterator[MagicMock]:
        """Patch the submitter's `validate_submission`.

        Yields:
            MagicMock: The patched method.
        """
        with patch.object(CrossSubmitter, "validate_submission") as validate:
            yield validate

    def test_read_frame_and_flags_reach_validate_submission(
        self, client: CrossClient, validate: MagicMock, tmp_path: Path
    ) -> None:
        """The frame read from disk and every flag reach `validate_submission`."""
        path = tmp_path / "bundle.csv"
        path.write_bytes(b"country,value\nNA,1.5")

        result = CrossSubmitter(client=client).validate_submission_file(
            "submission3",
            path,
            check_existing_primary_key=True,
            check_existing_foreign_key=False,
            check_dimension_granularity=False,
            lazy=False,
        )

        arguments = bound_arguments(VALIDATE_SUBMISSION, validate.call_args)
        assert arguments["name"] == "submission3"
        assert arguments["df"].loc[0, "country"] == "NA"
        assert arguments["df"].loc[0, "value"] == 1.5
        assert arguments["check_existing_primary_key"] is True
        assert arguments["check_existing_foreign_key"] is False
        assert arguments["check_dimension_granularity"] is False
        assert arguments["lazy"] is False
        assert result is validate.return_value

    def test_unsupported_extension_raises_before_validating(
        self, client: CrossClient, validate: MagicMock
    ) -> None:
        """An unaccepted extension raises `ValueError`; nothing is validated."""
        with pytest.raises(ValueError, match="Unsupported file extension"):
            CrossSubmitter(client=client).validate_submission_file(
                "submission3", Path("bundle.json")
            )

        validate.assert_not_called()


class TestSubmissionReportAndFile:
    """Report and file are pass-throughs to the submission service."""

    @pytest.mark.parametrize(
        ("submitter_method", "service_method"),
        [
            ("get_submission_report", "get_submission_info"),
            ("get_submission_file", "get_submission_file"),
        ],
    )
    def test_passes_the_uuid_through_and_returns_the_result_unchanged(
        self, client: CrossClient, submitter_method: str, service_method: str
    ) -> None:
        """The uuid reaches the service method and its result is returned as is."""
        uuid = "8f2b7c1e-3a4d-4e5f-9a6b-7c8d9e0f1a2b"
        with patch.object(SubmissionContractService, service_method) as service:
            result = getattr(CrossSubmitter(client=client), submitter_method)(uuid)

        service.assert_called_once_with(uuid)
        assert result is service.return_value
