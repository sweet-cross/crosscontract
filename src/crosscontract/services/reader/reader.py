import warnings
from typing import Any

import pandas as pd

from crosscontract.contracts.contracts.cross_contract import ContractType
from crosscontract.crossclient import CrossClient

from .variables import (
    CrossBaseDimension,
    CrossDataVariable,
    CrossDimension,
    CrossFlexibleDimension,
)


class CrossReader:
    """The data consumer's entry point to the CROSS platform.

    Loads the data of a contract by its name, on first access as an attribute
    or an item. Loading a data variable also loads the dimensions its foreign
    keys reference and attaches them to it, so its data can be filtered,
    aggregated and labelled along them with `get_data`.

    Examples:
        ```python
        from crosscontract import CrossReader

        reader = CrossReader(username="me@example.org", password="...")

        reader.contract_overview  # DataFrame of every contract

        gdp = reader.gdp  # or reader["gdp"]; a CrossDataVariable
        df = gdp.get_data(aggregation={"sector": 1}, use_titles=True)

        try:
            reader["no_such_contract"]
        except KeyError as error:
            # Raised for any variable that cannot be loaded; the cause,
            # e.g. a ResourceNotFoundError, is chained.
            print(error.__cause__)
        ```
    """

    def __init__(
        self,
        username: str | None = None,
        password: str | None = None,
        client: CrossClient | None = None,
    ):
        """Initialize the reader from either a client or username/password.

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
        self._variables: dict[str, CrossDataVariable | CrossBaseDimension] = {}

    def __getattr__(self, name: str) -> CrossDataVariable | CrossBaseDimension:
        """Get a variable as an attribute, loading it on first access.

        Args:
            name (str): The name of the contract.

        Returns:
            CrossDataVariable | CrossBaseDimension: The variable.

        Raises:
            AttributeError: If `name` starts with an underscore, or the variable
                cannot be loaded.
        """
        # 1. Prevent IDEs and Python internals from triggering API calls!
        if name.startswith("_"):
            raise AttributeError(
                f"'{self.__class__.__name__}' object has no attribute '{name}'"
            )

        # 2. Route through get_variable for auto-loading
        try:
            return self.get_variable(name)
        except KeyError as e:
            # 3. Cast the KeyError back to an AttributeError so Python's
            # internal hasattr() functions still work correctly.
            raise AttributeError(str(e)) from e

    def __getitem__(self, name: str) -> CrossDataVariable | CrossBaseDimension:
        """Get a variable as an item, loading it on first access.

        Args:
            name (str): The name of the contract.

        Returns:
            CrossDataVariable | CrossBaseDimension: The variable.

        Raises:
            KeyError: If the variable cannot be loaded.
        """
        return self.get_variable(name)

    def __dir__(self) -> list[str]:
        """List the attributes, including the variables loaded so far.

        Returns:
            list[str]: The attribute names, followed by the names of the loaded
                variables.
        """
        return list(super().__dir__()) + list(self._variables.keys())

    def get_contract_overview(
        self,
        contract_type: ContractType | list[ContractType] | None = None,
    ) -> pd.DataFrame:
        """Fetch an overview of available contracts from the CROSS platform.

        Args:
            contract_type (ContractType | list[ContractType] | None, optional):
                The contract type or types to restrict the result to, e.g.
                `"Dimension"` or `["Dimension", "FlexibleDimension"]`. Defaults
                to `None`, which returns every contract.

        Returns:
            pd.DataFrame: One row per contract, with the columns `name`,
                `title`, `description` and `contract_type`.

        Raises:
            CrossClientError: If the request to the platform fails.
        """
        df = self._client.contracts.overview()
        if contract_type is not None:
            wanted = (
                [contract_type]
                if isinstance(contract_type, str)
                else list(contract_type)
            )
            df = df[df["contract_type"].isin(wanted)]
        return df[["name", "title", "description", "contract_type"]]

    @property
    def contract_overview(self) -> pd.DataFrame:
        """Overview of every contract on the CROSS platform.

        Returns:
            pd.DataFrame: One row per contract, with the columns `name`,
                `title`, `description` and `contract_type`.

        Raises:
            CrossClientError: If the request to the platform fails.
        """
        return self.get_contract_overview()

    def add_variable(
        self,
        name: str,
        filters: dict[str, Any] | None = None,
        overwrite: bool = False,
    ) -> CrossDataVariable | CrossBaseDimension:
        """Add a variable to the reader by fetching it from the CROSS platform.

        A data variable is returned as a `CrossDataVariable`, with the dimensions
        its foreign keys reference loaded as well and attached to it. A
        `Dimension` contract is returned as a `CrossDimension`, a
        `FlexibleDimension` contract as a `CrossFlexibleDimension`.

        Args:
            name (str): The name of the contract. The variable is accessible in
                the reader under the same name.
            filters (dict[str, Any] | None, optional): **Deprecated**, and to be
                removed in a future release: filter at read time with
                `get_data(filters=...)` instead. Filters applied when fetching
                the data; ignored with a `FutureWarning` for a dimension
                contract. Defaults to `None`.
            overwrite (bool, optional): Whether to replace a data variable
                already loaded under `name`. Defaults to `False`.

        Returns:
            CrossDataVariable | CrossBaseDimension: The loaded variable.

        Raises:
            ValueError: If a variable is already loaded under `name` and it is
                a dimension or `overwrite` is `False`.
            CrossClientError: If fetching a contract fails, e.g.
                `ResourceNotFoundError` if no contract is stored under `name`.
        """
        if name in self._variables:
            if isinstance(self._variables[name], CrossBaseDimension):
                raise ValueError(
                    f"Variable '{name}' is a Dimension and cannot be overwritten."
                )
            if not overwrite:
                raise ValueError(
                    f"Variable '{name}' already exists in the reader. "
                    "Set overwrite=True to replace it."
                )

        cr = self._client.contracts.get(name)

        if cr.is_dimension:
            if filters is not None:
                warnings.warn(
                    "The 'filters' argument is deprecated and will be removed "
                    "in a future release; it is ignored for dimension contract "
                    f"'{name}'. Filter at read time instead: "
                    f"reader['{name}'].get_data(filters={{'col': [values]}}).",
                    FutureWarning,
                    stacklevel=2,
                )
            # Star schema: dimensions only self-reference, so there are no
            # external FKs to resolve here.
            wrapper_cls: type[CrossBaseDimension] = (
                CrossDimension
                if cr.contract.contract_type == "Dimension"
                else CrossFlexibleDimension
            )
            self._variables[name] = wrapper_cls(cr)
            return self._variables[name]

        # General / ValueVariable -> data variable; resolve FK targets directly.
        # Under the star schema, FK targets are always dimensions (which do not
        # have outgoing FKs), so a single-level walk is sufficient.
        var = CrossDataVariable(cr, filters=filters)
        self._variables[name] = var

        for fk in var.foreign_keys or []:
            ref_name = fk.reference.resource
            if ref_name is None:
                continue  # self-reference
            if ref_name not in self._variables:
                self.add_variable(ref_name)
            target = self._variables[ref_name]
            # Composite-FK dimensions are loaded but not auto-attached:
            # add_dimension keys by single column name. Users can still reach
            # them via reader[ref_name].
            if isinstance(target, CrossBaseDimension) and len(fk.fields) == 1:
                var.add_dimension(target)
        return var

    def get_variable(self, name: str) -> CrossDataVariable | CrossBaseDimension:
        """Get a variable, loading it from the CROSS platform on first access.

        Args:
            name (str): The name of the contract.

        Returns:
            CrossDataVariable | CrossBaseDimension: The variable.

        Raises:
            KeyError: If the variable cannot be loaded. The error that prevented
                it, e.g. a `ResourceNotFoundError`, is chained as its cause.
        """
        if name not in self._variables:
            try:
                # Auto-load the variable
                self.add_variable(name)
            except Exception as e:
                # Chain the exception using 'from e' so the user can see
                # IF it was a network/auth error from the client!
                raise KeyError(
                    f"Could not load variable '{name}' into the reader. "
                    f"Original error: {str(e)}"
                ) from e

        return self._variables[name]


class CrossRegistry(CrossReader):
    """The former name of `CrossReader`. Use `CrossReader` in new code.

    Deprecated: building a `CrossRegistry` emits a `FutureWarning`.
    """

    def __init__(
        self,
        username: str | None = None,
        password: str | None = None,
        client: CrossClient | None = None,
    ):
        """Initialize the reader, warning that `CrossRegistry` is deprecated.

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
        warnings.warn(
            "CrossRegistry is deprecated and will be removed in a future release. "
            "Use CrossReader instead.",
            FutureWarning,
            stacklevel=2,
        )
        super().__init__(username=username, password=password, client=client)
