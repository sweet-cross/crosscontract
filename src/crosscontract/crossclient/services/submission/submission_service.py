import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, BinaryIO
from uuid import UUID

import pandas as pd

from crosscontract.contracts.submission import SubmissionContract
from crosscontract.exceptions import SubmissionTimeoutError

from ...exception_factory import raise_from_response
from ...logger import logger
from .schemas import FINAL_SUBMISSION_STATES, Submission
from .submission_resource import SubmissionContractResource

if TYPE_CHECKING:  # pragma: no cover
    from ...crossclient import CrossClient


class SubmissionContractService:
    """Entry point for operations on submission contracts and their submissions."""

    _api_version_prefix = "/api/v1"

    def __init__(self, client: "CrossClient"):
        """Initialize the service.

        Args:
            client (CrossClient): The CrossClient instance to use for API calls.
        """
        self._client = client
        self._route = f"{self._client._base_url}{self._api_version_prefix}/submission"

    def create(self, contract: SubmissionContract) -> SubmissionContractResource:
        """Create a submission contract on the CROSS platform.

        Every target of the contract must name an existing, active data contract.
        If reading it back after the creation fails, the submission contract
        already exists; fetch it with `get` instead of calling `create` again.

        Args:
            contract (SubmissionContract): The submission contract to create.

        Returns:
            SubmissionContractResource: The created submission contract.

        Raises:
            CrossClientError: If the request fails, e.g. `PermissionDeniedError`
                if the caller is not a manager of the contract's project, or
                `ConflictError` if the name is taken or a target names a data
                contract that is missing or not active.
        """
        response = self._client.post(
            f"{self._route}/contract", json=contract.to_server()
        )
        raise_from_response(response)
        return self.get(contract.name)

    def get(self, name: str) -> SubmissionContractResource:
        """Get a submission contract by name.

        Args:
            name (str): The name of the submission contract.

        Returns:
            SubmissionContractResource: The submission contract.

        Raises:
            CrossClientError: If the request fails, e.g. `ResourceNotFoundError`
                if no submission contract of that name exists.
        """
        response = self._client.get(f"{self._route}/contract/{name}")
        raise_from_response(response)
        return SubmissionContractResource.from_response(self, response.json())

    def overview(self, project_name: str) -> pd.DataFrame:
        """Get an overview of a project's submission contracts.

        Args:
            project_name (str): The name of the project.

        Returns:
            pd.DataFrame: One row per submission contract, with the columns
                `name`, `project_name`, `title`, `description`, `tags`, and
                `allow_submissions`. Empty and without columns if the project has
                no submission contracts.

        Raises:
            CrossClientError: If the request fails, e.g. `ResourceNotFoundError`
                if the project does not exist.
        """
        return pd.DataFrame(
            self._client.get_items(
                f"{self._route}/contract", params={"project_name": project_name}
            )
        )

    def delete(self, name: str) -> None:
        """Delete a submission contract by name.

        The data contracts its targets name are not affected.

        Args:
            name (str): The name of the submission contract.

        Raises:
            CrossClientError: If the request fails, e.g. `ResourceNotFoundError`
                if no submission contract of that name exists.
        """
        response = self._client.delete(f"{self._route}/contract/{name}")
        raise_from_response(response)

    def set_allow_submissions(self, name: str, allow: bool) -> None:
        """Open or close a submission contract for submissions.

        Closing it stops new uploads; submissions already received are still
        processed. Setting the value it already has changes nothing.

        Args:
            name (str): The name of the submission contract.
            allow (bool): `True` to open the submission contract, `False` to
                close it.

        Raises:
            CrossClientError: If the request fails, e.g. `PermissionDeniedError`
                if the caller is not a manager of the contract's project.
        """
        response = self._client.request(
            "PUT",
            f"{self._route}/contract/{name}/allow-submissions",
            json={"allow_submissions": allow},
        )
        raise_from_response(response)

    def get_submission_report(self, uuid: UUID | str) -> Submission:
        """Get a Submission's metadata, state and processing outcome by its uuid.

        Args:
            uuid (UUID | str): The uuid of the submission.

        Returns:
            Submission: The submission, with `processing_outcome` filled once
                processing has produced one.

        Raises:
            CrossClientError: If the request fails, e.g. `ResourceNotFoundError`
                if no submission with that uuid exists.
        """
        response = self._client.get(f"{self._route}/{uuid}")
        raise_from_response(response)
        return Submission.model_validate(response.json())

    def wait_until_processed(
        self,
        submission: Submission | UUID | str,
        timeout: float = 300.0,
        poll_interval: float = 2.0,
        on_poll: Callable[[Submission], None] | None = None,
    ) -> Submission:
        """Poll a Submission until it is in a final state.

        A `rejected` or `failed` Submission is returned, not raised.

        Args:
            submission (Submission | UUID | str): The Submission or its uuid.
            timeout (float, optional): Seconds to wait before giving up. It
                bounds the waiting between polls: a poll already in flight at
                the deadline is completed, and a final state it returns is
                returned. Defaults to `300.0`.
            poll_interval (float, optional): Seconds between two polls.
                Defaults to `2.0`.
            on_poll (Callable[[Submission], None] | None, optional): Called with
                each polled Submission, the final one included. Defaults to
                `None`.

        Returns:
            Submission: The latest Submission, with its processing outcome.

        Raises:
            SubmissionTimeoutError: If no final state is reached within
                `timeout`; `last_state` holds the last state seen and `uuid`
                the Submission, to keep waiting on.
            CrossClientError: If a poll fails, e.g. `ResourceNotFoundError`.
        """
        uuid = submission.uuid if isinstance(submission, Submission) else submission
        deadline = time.monotonic() + timeout
        while True:
            latest = self.get_submission_report(uuid)
            if on_poll is not None:
                on_poll(latest)
            if latest.state in FINAL_SUBMISSION_STATES:
                return latest
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise SubmissionTimeoutError(
                    f"Submission {uuid} did not reach a final state within "
                    f"{timeout} seconds; last state: '{latest.state}'.",
                    uuid=str(uuid),
                    last_state=latest.state,
                )
            logger.debug(
                "Submission %s is '%s' after %.1f s; polling again in %.1f s.",
                uuid,
                latest.state,
                timeout - remaining,
                min(poll_interval, remaining),
            )
            time.sleep(min(poll_interval, remaining))

    def get_submission_file(self, uuid: UUID | str) -> bytes:
        """Download a Submission's original file, exactly as uploaded.

        Args:
            uuid (UUID | str): The uuid of the submission.

        Returns:
            bytes: The content of the uploaded file.

        Raises:
            CrossClientError: If the request fails, e.g. `ResourceNotFoundError`
                if no submission with that uuid exists, or `PermissionDeniedError`
                if the caller may not read it.
        """
        response = self._client.get(f"{self._route}/{uuid}/data")
        raise_from_response(response)
        return response.content

    def delete_submission(self, uuid: UUID | str, delete_current: bool = False) -> None:
        """Delete a Submission with its record and files.

        Without `delete_current`, only `rejected`, `failed` or `superseded`
        Submissions are deleted; a `received` or `processing` one gives a
        `ConflictError`. With `delete_current=True` a `current` Submission is
        deleted too: its rows are removed from every target, and the
        predecessor is not restored. Only a Manager or superuser may delete.

        Args:
            uuid (UUID | str): The uuid of the submission.
            delete_current (bool, optional): Also allow deleting a `current`
                Submission. Defaults to `False`.

        Raises:
            CrossClientError: If the request fails, e.g. `ConflictError` if the
                state does not allow deletion, `PermissionDeniedError` if the
                caller is not a Manager, or `ResourceNotFoundError` if no
                submission with that uuid exists.
        """
        params = {"delete_current": "true"} if delete_current else None
        response = self._client.delete(f"{self._route}/{uuid}", params=params)
        raise_from_response(response)

    def list_submissions(self, name: str) -> list[Submission]:
        """List every submission of a submission contract, oldest first.

        Args:
            name (str): The name of the submission contract.

        Returns:
            list[Submission]: The submissions.

        Raises:
            CrossClientError: If the request fails, e.g. `ResourceNotFoundError`
                if no submission contract of that name exists.
        """
        items = self._client.get_items(f"{self._route}/contract/{name}/data")
        return [Submission.model_validate(item) for item in items]

    def get_current_submissions(self, name: str) -> pd.DataFrame:
        """Get the current Submissions of a submission contract, one row per target.

        The replace-key columns keep the plain names of the replace-key fields.
        A field named `uuid`, `submitted_by`, `created_at` or `original_filename`
        replaces that column's value; a field named `target`, `data_contract` or
        `rows` is dropped in favour of the target's value. `created_at` is an
        ISO 8601 string.

        Args:
            name (str): The name of the submission contract.

        Returns:
            pd.DataFrame: The columns `uuid`, `submitted_by`, `created_at`,
                `original_filename`, one column per replace-key field, then
                `target`, `data_contract` and `rows`. With `replace_key: "all"`
                there are no replace-key columns. Empty and without columns if
                the contract has no current Submissions.

        Raises:
            CrossClientError: If the request fails, e.g. `ResourceNotFoundError`
                if no submission contract of that name exists.
        """
        response = self._client.get(f"{self._route}/contract/{name}/overview")
        raise_from_response(response)
        return pd.DataFrame(self._extract_submission_rows(response.json()))

    def get_project_current_submissions(self, project_name: str) -> pd.DataFrame:
        """Get the current Submissions of all submission contracts of a project.

        One row per current Submission and target. The columns are those of
        `get_current_submissions` with `submission_contract_name` first.
        Replace-key columns are combined across contracts and are `NaN` where a
        contract lacks them, which turns integer values in such a column into
        floats. A field first seen in a later contract lands after `rows`. A
        replace-key field named `submission_contract_name` replaces the contract
        name.

        Args:
            project_name (str): The name of the project.

        Returns:
            pd.DataFrame: The rows of all contracts. Empty and without columns
                if no contract of the project has current Submissions.

        Raises:
            CrossClientError: If the request fails, e.g. `ResourceNotFoundError`
                if the project does not exist.
        """
        overviews = self._client.get_items(
            f"{self._client._base_url}{self._api_version_prefix}"
            f"/project/{project_name}/submissions/overview"
        )
        return pd.DataFrame(
            [
                {
                    "submission_contract_name": overview["submission_contract_name"],
                    **row,
                }
                for overview in overviews
                for row in self._extract_submission_rows(overview)
            ]
        )

    @staticmethod
    def _extract_submission_rows(overview: dict[str, Any]) -> list[dict[str, Any]]:
        """Flatten one submission contract overview into rows.

        Gives one row per current Submission and target.

        Args:
            overview (dict[str, Any]): The overview of one submission contract,
                as returned by the platform.

        Returns:
            list[dict[str, Any]]: The rows, keyed `uuid`, `submitted_by`,
                `created_at`, `original_filename`, the replace-key fields, then
                `target`, `data_contract` and `rows`.
        """
        return [
            {
                "uuid": entry["uuid"],
                "submitted_by": entry["submitted_by"],
                "created_at": entry["created_at"],
                "original_filename": entry["original_filename"],
                **entry["replace_key_values"],
                "target": target["target"],
                "data_contract": target["data_contract"],
                "rows": target["rows"],
            }
            for entry in overview["entries"]
            for target in entry["targets"]
        ]

    def _upload_submission(
        self, name: str, file: bytes | BinaryIO, filename: str
    ) -> Submission:
        """Upload a bundle file under the given submission contract, unvalidated.

        The file is sent unchanged. The CROSS platform reads its format from
        the extension of `filename` and rejects formats it does not support.
        Use `SubmissionContractResource.submit` to validate a bundle before it
        is uploaded.

        Args:
            name (str): The name of the submission contract.
            file (bytes | BinaryIO): The content of the bundle file, as bytes or
                as a binary file object positioned at its start.
            filename (str): The name of the uploaded file,
                including its extension, e.g. `bundle.parquet`.

        Returns:
            Submission: The created submission, in state `received`.

        Raises:
            ValidationError: The platform refused the bundle, e.g. because rows
                are claimed by no target; `to_list()` gives the refused routing
                values with their row counts.
            CrossClientError: If the request fails, e.g. `PermissionDeniedError`
                if the caller may not submit to the contract's project, or
                `ResourceNotFoundError` if no submission contract of that name
                exists.
        """
        response = self._client.post(
            f"{self._route}/contract/{name}/data",
            files={"file": (filename, file)},
        )
        raise_from_response(response)
        return Submission.model_validate(response.json())
