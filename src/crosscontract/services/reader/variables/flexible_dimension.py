from .base_dimension import CrossBaseDimension


class CrossFlexibleDimension(CrossBaseDimension):
    """A dimension without a hierarchy, loaded from a `FlexibleDimension` contract.

    Its members carry the fields the contract defines, always including `label`
    and `description`. It cannot be used for level or ID aggregation in
    `CrossDataVariable.get_data`.
    """

    def __str__(self) -> str:
        """Describe the dimension by its name.

        Returns:
            str: `FlexibleDimension(name=...)`.
        """
        return f"FlexibleDimension(name={self.name})"
