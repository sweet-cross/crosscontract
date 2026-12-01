from abc import ABC
from typing import Self

import pandas as pd

from crosscontract.contracts.schema.fields.base import BaseField
from crosscontract.contracts.schema.reference import ForeignKeys
from crosscontract.crossclient import CrossClient
from crosscontract.crossclient.services import ContractResource


class CrossBaseVariable(ABC):  # noqa: B024
    """Abstract base for the variables a `CrossReader` loads from the CROSS platform.

    Holds a contract fetched from the platform and its data, which is fetched on
    first access to `data` and kept until `clear_data_cache` is called.
    """

    def __init__(
        self,
        contract_resource: ContractResource,
    ):
        """Initialize the variable from a fetched contract.

        Args:
            contract_resource (ContractResource): The contract as fetched from
                the CROSS platform.
        """
        self._contract_resource = contract_resource
        self._data: pd.DataFrame | None = None

    @classmethod
    def from_client(
        cls,
        client: CrossClient,
        contract_name: str,
    ) -> Self:
        """Build the variable from a contract fetched through a client.

        Args:
            client (CrossClient): The client to fetch the contract with.
            contract_name (str): The name of the contract.

        Returns:
            Self: The variable.

        Raises:
            CrossClientError: If fetching the contract fails, e.g.
                `ResourceNotFoundError` if no contract is stored under
                `contract_name`.
        """
        cr = client.contracts.get(contract_name)
        return cls(contract_resource=cr)

    @property
    def contract_resource(self) -> ContractResource:
        """The contract as fetched from the CROSS platform.

        Returns:
            ContractResource: The fetched contract.
        """
        return self._contract_resource

    @property
    def name(self) -> str:
        """The name of the variable.

        Returns:
            str: The name of the contract.
        """
        return self.contract_resource.contract.name

    @property
    def description(self) -> str:
        """The description of the variable.

        Returns:
            str: The description of the contract.
        """
        return self.contract_resource.contract.description

    @property
    def title(self) -> str | None:
        """The title of the variable.

        Returns:
            str | None: The title of the contract, or `None` if it has none.
        """
        return getattr(self.contract_resource.contract, "title", None)

    @property
    def foreign_keys(self) -> ForeignKeys:
        """The foreign keys of the variable.

        Returns:
            ForeignKeys: The foreign keys of the contract's table schema.
        """
        return self._contract_resource.contract.tableschema.foreignKeys

    @property
    def data(self) -> pd.DataFrame:
        """The data of the variable, fetched from the CROSS platform on first access.

        Returns:
            pd.DataFrame: A copy of the data.

        Raises:
            CrossClientError: If fetching the data fails.
        """
        if self._data is None:
            self._data = self._fetch_data()
        return self._data.copy()

    @property
    def fields(self) -> tuple[BaseField, ...]:
        """The fields of the variable.

        Returns:
            tuple[BaseField, ...]: The fields of the contract's table schema.
        """
        return tuple(self.contract_resource.contract.tableschema.fields)

    @property
    def field_names(self) -> list[str]:
        """The names of the variable's fields.

        Returns:
            list[str]: The field names, in the order of the table schema.
        """
        return [field.name for field in self.fields]

    def clear_data_cache(self):
        """Drop the kept data, so the next access fetches it again."""
        self._data = None

    def _fetch_data(self) -> pd.DataFrame:
        """Fetch the data of the variable from the CROSS platform.

        Returns:
            pd.DataFrame: The data of the contract.

        Raises:
            CrossClientError: If the request to the platform fails.
        """
        df = self.contract_resource.get_data()
        return df
