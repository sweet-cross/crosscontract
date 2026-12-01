from abc import ABC

import pandas as pd

from crosscontract.crossclient.services import ContractResource

from .base_variable import CrossBaseVariable


class CrossBaseDimension(CrossBaseVariable, ABC):
    """Abstract base for the dimensions a `CrossReader` loads.

    A `Dimension` contract loads as a `CrossDimension`, a `FlexibleDimension`
    contract as a `CrossFlexibleDimension`. Both offer lookups from a member's
    ID to its label and colour.
    """

    def __init__(self, contract_resource: ContractResource):
        """Initialize the dimension from a fetched contract.

        Args:
            contract_resource (ContractResource): The dimension contract as
                fetched from the CROSS platform.
        """
        super().__init__(contract_resource)
        self._label_map: dict[str, str] | None = None
        self._color_map: dict[str, str] | None = None

    @property
    def label_map(self) -> dict[str, str]:
        """The label of each member.

        Returns:
            dict[str, str]: A copy of the mapping from each member's primary key
                value to its `label`.

        Raises:
            CrossClientError: If fetching the data fails.
        """
        if self._label_map is None:
            id_field = self.contract_resource.contract.tableschema.primaryKey.root[0]
            df = self.data
            self._label_map = dict(zip(df[id_field], df["label"], strict=True))
        return self._label_map.copy()

    @property
    def color_map(self) -> dict[str, str]:
        """The colour of each member.

        Returns:
            dict[str, str]: The mapping from each member's primary key value to
                its `color`, leaving out members without one. Empty if the
                dimension has no `color` field.

        Raises:
            CrossClientError: If fetching the data fails.
        """
        df = self.data
        if "color" not in df.columns:
            return {}
        if self._color_map is None:
            id_field = self.contract_resource.contract.tableschema.primaryKey.root[0]
            self._color_map = dict(zip(df[id_field], df["color"], strict=True))
        # filter out empty/null colors
        return {
            k: v for k, v in self._color_map.items() if not pd.isna(v) and v != ""
        }  # filter out empty/null colors

    def clear_data_cache(self):
        """Drop the kept data and lookups, so the next access fetches them again."""
        super().clear_data_cache()
        self._label_map = None
        self._color_map = None
