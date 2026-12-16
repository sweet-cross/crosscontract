import time
from collections.abc import Callable, Generator
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID

import pandas as pd

from crosscontract.crossclient import CrossClient, Submission
from crosscontract.crossclient.services.submission.schemas import (
    FINAL_SUBMISSION_STATES,
)
from crosscontract.handlers import read_csv_file, read_excel_bundle, read_parquet_file

_EXCEL_EXTENSIONS = (".xls", ".xlsx", ".xlsm", ".ods")


@contextmanager
def _progress_printer(
    verbose: bool,
) -> Generator[Callable[[Submission], None] | None, None, None]:
    """Provide an `on_poll` callback that prints the wait progress.

    Each poll rewrites the current line with the state and the time spent in
    it; a state change starts a new line. The final state ends its line with
    the total time since the first poll. A line still open when the block
    exits, e.g. on a timeout, is ended.

    Args:
        verbose (bool): Whether to print at all.

    Yields:
        Callable[[Submission], None] | None: The callback, or `None` if not
            verbose.
    """
    if not verbose:
        yield None
        return

    state: str | None = None
    started: float | None = None
    since = 0.0
    line_open = False

    def on_poll(submission: Submission) -> None:
        """Print one progress line for a polled Submission.

        Args:
            submission (Submission): The Submission just polled.
        """
        nonlocal state, started, since, line_open
        now = time.monotonic()
        if started is None:
            started = now
        if submission.state != state:
            if line_open:
                print()
            state, since = submission.state, now
        line_open = submission.state not in FINAL_SUBMISSION_STATES
        minutes, seconds = divmod(int(now - (since if line_open else started)), 60)
        spent = f"{minutes} min {seconds:02d} s" if minutes else f"{seconds} s"
        if line_open:
            print(f"{submission.state:<11} after {spent}", end="\r")
        else:
            print(f"{submission.state:<11} after {spent} in total")

    try:
        yield on_poll
    finally:
        if line_open:
            print()


class CrossSubmitter:
    """The data provider's entry point to the CROSS platform.

    The write-side counterpart of `CrossReader`, constructed the same way.
    Validating and submitting take the name of a submission contract stored on
    the platform; following a Submission afterwards takes the Submission or its
    uuid. To validate a local `SubmissionContract`, use
    `SubmissionHandler(contract, df).validate_submission(resolver)`; before
    creating it on the platform, `contract.validate_references(resolver)` also
    checks that every target's contract declares the `replace_key` columns.

    Validation performed here is advisory: it sees only what the calling user
    may read, and the platform re-validates on ingest.

    Examples:
        ```python
        from crosscontract import CrossSubmitter
        from crosscontract.exceptions import SubmissionTimeoutError

        submitter = CrossSubmitter(username="me@example.org", password="...")

        # Check the file first; raises on the first failing step.
        submitter.validate_submission_file("my_contract", "data.xlsx")

        try:
            submission = submitter.submit_file(
                "my_contract", "data.xlsx", wait=True, verbose=True
            )
        except SubmissionTimeoutError as error:
            # The upload succeeded; keep waiting on the same Submission.
            submission = submitter.wait_until_processed(error.uuid, timeout=900)

        if submission.state == "rejected":  # returned, not raised
            print(submission.processing_outcome)
        ```
    """

    def __init__(
        self,
        username: str | None = None,
        password: str | None = None,
        client: CrossClient | None = None,
    ):
        """Initialize the submitter from either a client or username/password.

        Args:
            username (str | None, optional): The username or email to connect to
                the CROSS platform. Ignored when `client` is given. Defaults to
                `None`.
            password (str | None, optional): The password to connect to the CROSS
                platform. Ignored when `client` is given. Defaults to `None`.
            client (CrossClient | None, optional): An existing client. When given
                it is used as-is, otherwise a new one is built from `username`
                and `password`. Defaults to `None`.

        Raises:
            ValueError: If no `client` is given and `username` or `password` is
                missing.
        """
        if client is None:
            if username is None or password is None:
                raise ValueError(
                    "Either a CrossClient instance or both username and password must "
                    "be provided."
                )
            client = CrossClient(username=username, password=password)

        self._client = client

    def _read_bundle_file(self, name: str, path: str | Path) -> pd.DataFrame:
        """Read a bundle from a file with the reader for its extension.

        The extension is compared case-insensitively: `.csv`, `.parquet`, or
        `.xls`, `.xlsx`, `.xlsm` and `.ods` for an Excel workbook, which is read
        as the submission contract stored under `name` describes.

        Args:
            name (str): The name of the stored submission contract.
            path (str | Path): The path of the file to read.

        Returns:
            pd.DataFrame: The bundle as read from the file.

        Raises:
            ValueError: The extension of `path` is not one of the accepted ones.
            FileNotFoundError: The file does not exist.
            FileReadError: The file cannot be read in its format.
            CrossClientError: Fetching the submission contract for an Excel
                workbook failed.
        """
        path = Path(path)
        extension = path.suffix.lower()
        if extension == ".csv":
            return read_csv_file(path)
        if extension == ".parquet":
            return read_parquet_file(path)
        if extension in _EXCEL_EXTENSIONS:
            return read_excel_bundle(self._client.submissions.get(name).contract, path)
        accepted = [".csv", ".parquet", *_EXCEL_EXTENSIONS]
        raise ValueError(
            f"Unsupported file extension '{path.suffix}'. "
            f"Accepted extensions: {', '.join(accepted)}."
        )

    def submit(
        self,
        name: str,
        df: pd.DataFrame,
        filename: str | None = None,
        validate: bool = True,
        wait: bool = False,
        timeout: float = 300.0,
        verbose: bool = False,
    ) -> Submission:
        """Validate a delivered bundle, then submit it to the CROSS platform.

        Fetches the submission contract by `name` and uploads the bundle as a
        parquet file, exactly as handed in. With `validate=True` the bundle is
        first checked as by `validate_submission` with its defaults, and
        nothing is uploaded if any check fails. To validate with other
        settings, call `validate_submission` with the flags you need and then
        `submit(name, df, validate=False)`.

        Validation here is advisory: the platform validates the submission
        again on ingest and can still reject it. Processing on the platform is
        asynchronous: without `wait`, the returned Submission is only
        `received`; with `wait=True` this call returns once processing has
        finished.

        Args:
            name (str): The name of the stored submission contract.
            df (pd.DataFrame): The bundle as delivered.
            filename (str | None, optional): The stem of the uploaded file;
                `.parquet` is appended. Defaults to `None`, which names the file
                after the submission contract and the UTC time of the upload,
                e.g. `my_contract_20261017124301.parquet`.
            validate (bool, optional): Whether to validate the bundle before
                uploading it. Defaults to `True`.
            wait (bool, optional): Whether to wait until the platform has
                processed the submission. Defaults to `False`.
            timeout (float, optional): Seconds to wait before giving up. Only
                used with `wait=True`. Defaults to `300.0`.
            verbose (bool, optional): Whether to print the wait progress, one
                line per state, updated in place at every poll. Only used with
                `wait=True`. Defaults to `False`.

        Returns:
            Submission: The created submission, in state `received`; with
                `wait=True`, the Submission in its final state, with its
                processing outcome. A `rejected` or `failed` one is returned,
                not raised.

        Raises:
            SchemaValidationError: The bundle does not satisfy the submission
                contract's own schema. Only with `validate=True`.
            UnclaimedRowsError: The bundle holds rows no target claims. Only
                with `validate=True`.
            TargetValidationError: At least one target's data failed. Only with
                `validate=True`.
            ValueError: A target names a contract that cannot be read. Only
                with `validate=True`.
            KeyError: A column named by a target's `filters` is absent from the
                bundle. Only with `validate=True`.
            pyarrow.ArrowException: The bundle cannot be written as parquet,
                e.g. `ArrowTypeError` or `ArrowInvalid` for a column mixing
                strings and integers. With `validate=True` this is raised
                before anything is uploaded; cast the column to one type
                before submitting.
            ValidationError: The platform refused the bundle at upload, e.g.
                because rows are claimed by no target; `to_list()` gives the
                refused routing values with their row counts. With
                `validate=True` such a bundle is caught before the upload.
            CrossClientError: A request to the platform failed, e.g.
                `ResourceNotFoundError` if no submission contract is stored
                under `name`, or `PermissionDeniedError` if the caller may not
                submit to the contract's project.
            SubmissionTimeoutError: With `wait=True`, no final state was
                reached within `timeout`. The upload itself has succeeded;
                keep waiting with `wait_until_processed(error.uuid)`.
        """
        resource = self._client.submissions.get(name)
        with _progress_printer(verbose and wait) as on_poll:
            return resource.submit(
                df,
                filename=filename,
                validate=validate,
                wait=wait,
                timeout=timeout,
                on_poll=on_poll,
            )

    def submit_file(
        self,
        name: str,
        path: str | Path,
        filename: str | None = None,
        validate: bool = True,
        wait: bool = False,
        timeout: float = 300.0,
        verbose: bool = False,
    ) -> Submission:
        """Read a bundle from a file, then submit it to the CROSS platform.

        Reads the file with the reader for its extension, compared
        case-insensitively: `.csv`, `.parquet`, or `.xls`, `.xlsx`, `.xlsm` and
        `.ods` for an Excel workbook, which is read as the submission contract
        stored under `name` describes. The frame is then handed to `submit`, so
        it is always uploaded as parquet, whatever the format of the file. Also
        raises what `submit` raises.

        Args:
            name (str): The name of the stored submission contract.
            path (str | Path): The path of the file to read.
            filename (str | None, optional): The stem of the uploaded file, as in
                `submit`. Defaults to `None`.
            validate (bool, optional): Whether to validate the bundle before
                uploading it. Defaults to `True`.
            wait (bool, optional): Whether to wait until the platform has
                processed the submission. Defaults to `False`.
            timeout (float, optional): Seconds to wait before giving up. Only
                used with `wait=True`. Defaults to `300.0`.
            verbose (bool, optional): Whether to print the wait progress. Only
                used with `wait=True`. Defaults to `False`.

        Returns:
            Submission: The created submission, in state `received`; with
                `wait=True`, the Submission in its final state.

        Raises:
            SubmissionTimeoutError: With `wait=True`, no final state was
                reached within `timeout`. The upload itself has succeeded;
                keep waiting with `wait_until_processed(error.uuid)`.
            ValueError: The extension of `path` is not one of the accepted ones.
            FileNotFoundError: The file does not exist.
            FileReadError: The file cannot be read in its format. Nothing is
                uploaded.
            CrossClientError: A request to the platform failed, e.g.
                `ResourceNotFoundError` if no submission contract is stored
                under `name`.
        """
        return self.submit(
            name,
            self._read_bundle_file(name, path),
            filename=filename,
            validate=validate,
            wait=wait,
            timeout=timeout,
            verbose=verbose,
        )

    def wait_until_processed(
        self,
        submission: Submission | UUID | str,
        timeout: float = 300.0,
        poll_interval: float = 2.0,
        verbose: bool = False,
    ) -> Submission:
        """Wait until a Submission is in a final state.

        A `rejected` or `failed` Submission is returned, not raised. Each poll
        that finds the Submission still in progress is logged at `DEBUG` on
        the `crossclient` logger.

        Args:
            submission (Submission | UUID | str): The Submission or its uuid.
            timeout (float, optional): Seconds to wait before giving up. It
                bounds the waiting between polls: a poll already in flight at
                the deadline is completed, and a final state it returns is
                returned. Defaults to `300.0`.
            poll_interval (float, optional): Seconds between two polls.
                Defaults to `2.0`.
            verbose (bool, optional): Whether to print the progress, one line
                per state, updated in place at every poll. Defaults to `False`.

        Returns:
            Submission: The latest Submission, with its processing outcome.

        Raises:
            SubmissionTimeoutError: If no final state is reached within
                `timeout`.
            CrossClientError: If a poll fails.
        """
        with _progress_printer(verbose) as on_poll:
            return self._client.submissions.wait_until_processed(
                submission,
                timeout=timeout,
                poll_interval=poll_interval,
                on_poll=on_poll,
            )

    def validate_submission(
        self,
        name: str,
        df: pd.DataFrame,
        check_existing_primary_key: bool = False,
        check_existing_foreign_key: bool = True,
        check_dimension_granularity: bool = True,
        lazy: bool = True,
    ) -> dict[str, pd.DataFrame]:
        """Validate a delivered bundle against a stored submission contract.

        Fetches the submission contract by `name` and runs
        `SubmissionHandler.validate_submission` on it, reading the target
        contracts and their stored values from the CROSS platform. The steps
        stop at the first failure; see that method for what each check covers.
        By default the stored primary keys are not checked, because a
        submission replaces the rows stored under its `replace_key`.

        Args:
            name (str): The name of the stored submission contract.
            df (pd.DataFrame): The bundle as delivered.
            check_existing_primary_key (bool): If True, also check each target's
                primary key against the values already stored for the contract
                it names, including the rows this submission would replace.
                Defaults to False.
            check_existing_foreign_key (bool): If True, also check each target's
                foreign keys against the values already stored for the contracts
                they reference. Defaults to True.
            check_dimension_granularity (bool): If True, also check that no
                ValueVariable target reports a dimension member alongside one of
                its descendants. Defaults to True.
            lazy (bool): If True, collect all of a step's validation errors and
                raise them together. If False, raise the first error
                encountered. Defaults to True.

        Returns:
            dict[str, pd.DataFrame]: The validated, coerced target data, keyed
                by target name.

        Raises:
            SchemaValidationError: The bundle does not satisfy the submission
                contract's own schema.
            UnclaimedRowsError: The bundle holds rows no target claims.
            TargetValidationError: At least one target's data failed, holding
                one entry per failing target.
            ValueError: A target names a contract that cannot be read.
            KeyError: A column named by a target's `filters` is absent from the
                bundle.
            pyarrow.ArrowException: The bundle cannot be written as parquet,
                e.g. `ArrowTypeError` or `ArrowInvalid` for a column mixing
                strings and integers.
            CrossClientError: A read from the CROSS platform failed, e.g.
                `ResourceNotFoundError` if no submission contract is stored
                under `name`.
        """
        return self._client.submissions.get(name).validate_submission(
            df=df,
            check_existing_primary_key=check_existing_primary_key,
            check_existing_foreign_key=check_existing_foreign_key,
            check_dimension_granularity=check_dimension_granularity,
            lazy=lazy,
        )

    def validate_submission_file(
        self,
        name: str,
        path: str | Path,
        check_existing_primary_key: bool = False,
        check_existing_foreign_key: bool = True,
        check_dimension_granularity: bool = True,
        lazy: bool = True,
    ) -> dict[str, pd.DataFrame]:
        """Read a bundle from a file, then validate it against a stored contract.

        Reads the file as `submit_file` does, then hands the frame to
        `validate_submission`. Nothing is uploaded. Raises what `submit_file`
        would raise before uploading.

        Args:
            name (str): The name of the stored submission contract.
            path (str | Path): The path of the file to read.
            check_existing_primary_key (bool): As in `validate_submission`.
                Defaults to False.
            check_existing_foreign_key (bool): As in `validate_submission`.
                Defaults to True.
            check_dimension_granularity (bool): As in `validate_submission`.
                Defaults to True.
            lazy (bool): As in `validate_submission`. Defaults to True.

        Returns:
            dict[str, pd.DataFrame]: The validated, coerced target data, keyed
                by target name.

        Raises:
            ValueError: The extension of `path` is not one of the accepted
                ones, or a target names a contract that cannot be read.
            FileNotFoundError: The file does not exist.
            FileReadError: The file cannot be read in its format.
            SchemaValidationError: The bundle does not satisfy the submission
                contract's own schema.
            UnclaimedRowsError: The bundle holds rows no target claims.
            TargetValidationError: At least one target's data failed.
            KeyError: A column named by a target's `filters` is absent from the
                bundle.
            pyarrow.ArrowException: The bundle cannot be written as parquet,
                e.g. `ArrowTypeError` or `ArrowInvalid` for a column mixing
                strings and integers.
            CrossClientError: A read from the CROSS platform failed, e.g.
                `ResourceNotFoundError` if no submission contract is stored
                under `name`.
        """
        return self.validate_submission(
            name,
            self._read_bundle_file(name, path),
            check_existing_primary_key=check_existing_primary_key,
            check_existing_foreign_key=check_existing_foreign_key,
            check_dimension_granularity=check_dimension_granularity,
            lazy=lazy,
        )

    def get_submission_report(self, uuid: UUID | str) -> Submission:
        """Get a Submission's state and, once processed, its processing outcome.

        Args:
            uuid (UUID | str): The uuid of the Submission.

        Returns:
            Submission: The Submission with its current `state`. Its
                `processing_outcome` holds the row counts of a `current`
                Submission or the failures of a `rejected` one, and is `None`
                until processing has produced one.

        Raises:
            CrossClientError: The request to the platform failed, e.g.
                `ResourceNotFoundError` if no Submission with that uuid exists.
        """
        return self._client.submissions.get_submission_report(uuid)

    def get_submission_file(self, uuid: UUID | str) -> bytes:
        """Download the file of a Submission, exactly as it was uploaded.

        The content is not parsed: its format is that of the uploaded file,
        whose name `Submission.original_filename` gives, e.g. a parquet file
        for a bundle submitted with `submit`.

        Args:
            uuid (UUID | str): The uuid of the Submission.

        Returns:
            bytes: The content of the uploaded file.

        Raises:
            CrossClientError: The request to the platform failed, e.g.
                `ResourceNotFoundError` if no Submission with that uuid exists,
                or `PermissionDeniedError` if the caller may not read it.
        """
        return self._client.submissions.get_submission_file(uuid)
