from typing import Any

import numpy as np
import pandas as pd

from crosscontract.crossclient.services import ContractResource

from .base_dimension import CrossBaseDimension


class CrossDimension(CrossBaseDimension):
    """A hierarchical dimension, loaded from a `Dimension` contract.

    Each member has an `id`, a `level` and a `parent_id`, starting from level 0
    at the top. The hierarchy lets `CrossDataVariable.get_data` roll a column
    referencing the dimension up to a level or to a set of members.
    """

    def __init__(
        self,
        contract_resource: ContractResource,
    ):
        """Initialize the dimension from a fetched contract.

        Args:
            contract_resource (ContractResource): The `Dimension` contract as
                fetched from the CROSS platform.
        """
        super().__init__(contract_resource)
        self._ancestor_maps: dict[int, dict[str, str]] | None = None
        self._ancestry_chains: dict[Any, list[Any]] | None = None

    def __str__(self) -> str:
        """Describe the dimension by its name.

        Returns:
            str: `Dimension(name=...)`.
        """
        return f"Dimension(name={self.name})"

    @property
    def ancestor_maps(self) -> dict[int, dict[str, str]]:
        """The ancestor of each member at each level above the deepest.

        A member at or above a level is its own ancestor at that level.

        Returns:
            dict[int, dict[str, str]]: A copy of the mapping from each level to
                a mapping from every member's ID to its ancestor's ID at that
                level.

        Raises:
            CrossClientError: If fetching the data fails.
        """
        if self._ancestor_maps is None:
            self._ancestor_maps = self._build_ancestor_maps()
        # return copy
        return {level: mapping.copy() for level, mapping in self._ancestor_maps.items()}

    def _build_ancestor_maps(self) -> dict[int, dict[str, str]]:
        """Build the ancestor of each member at each level above the deepest.

        Returns:
            dict[int, dict[str, str]]: The mapping from each level to a mapping
                from every member's ID to its ancestor's ID at that level.

        Raises:
            CrossClientError: If fetching the data fails.
        """
        dim = self.data.set_index("id")
        max_level = int(dim["level"].max())

        ids = dim.index.values
        levels = dim["level"].values
        parents = dim["parent_id"].values

        # Map each id to a positional index for fast numpy lookups
        id_to_pos = {id_val: pos for pos, id_val in enumerate(ids)}
        parent_pos = np.array([id_to_pos.get(p, i) for i, p in enumerate(parents)])

        ancestor_maps = {}
        for agg_level in range(max_level):
            # Start with each node as its own ancestor (by position)
            anc = np.arange(len(ids))

            # Walk one level at a time, low → high.
            # Nodes at level <= agg_level keep themselves.
            # At each higher level, inherit the (already-resolved) parent's ancestor.
            for lvl in range(agg_level + 1, max_level + 1):
                mask = levels == lvl
                anc[mask] = anc[parent_pos[mask]]

            ancestor_maps[agg_level] = dict(zip(ids, ids[anc], strict=True))

        return ancestor_maps

    def _build_ancestry_chains(self) -> dict[Any, list[Any]]:
        """Build the chain of ancestors of every member.

        Each chain starts with the member itself and walks up through its
        parents to the top, e.g. `["leaf_1", "cat_a", "total"]` in a
        three-level hierarchy.

        Returns:
            dict[Any, list[Any]]: The mapping from each member's ID to its chain.

        Raises:
            CrossClientError: If fetching the data fails.
        """
        df_dim = self.data.set_index("id")
        chains: dict[Any, list[Any]] = {}
        for node_id in df_dim.index:
            chain = []
            current = node_id
            seen = set()
            while current is not None and not pd.isna(current):
                if current in seen:
                    break
                chain.append(current)
                seen.add(current)
                current = (
                    df_dim.at[current, "parent_id"] if current in df_dim.index else None
                )
            chains[node_id] = chain
        return chains

    def get_ancestor_map_by_ids(self, target_ids: list[Any]) -> dict[Any, Any]:
        """Map every member to its nearest ancestor among the target members.

        A target member maps to itself. A member with no ancestor among the
        targets is left out of the mapping.

        Args:
            target_ids (list[Any]): The IDs of the target members.

        Returns:
            dict[Any, Any]: The mapping from each member's ID to the ID of its
                nearest target.

        Raises:
            CrossClientError: If fetching the data fails.
        """
        if self._ancestry_chains is None:
            self._ancestry_chains = self._build_ancestry_chains()

        target_set = set(target_ids)
        dim_map: dict[Any, Any] = {}
        for node_id, chain in self._ancestry_chains.items():
            for ancestor in chain:
                if ancestor in target_set:
                    dim_map[node_id] = ancestor
                    break
        return dim_map

    def clear_data_cache(self):
        """Drop the kept data and lookups, so the next access fetches them again."""
        super().clear_data_cache()
        self._ancestor_maps = None
        self._ancestry_chains = None
